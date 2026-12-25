-- Execute DANS le jeu : prend une "photo" de la salle et la restaure.
-- Cela evite de recharger le niveau entre deux essais.
local LuaHelpers = require("#TAS.EverestInterop.Lua.LuaHelpers")
local Journal = require("#Celeste.Mod.Logger")
local Info = require("#Celeste.Mod.LogLevel").Info
local Moteur = require("#Monocle.Engine")
local Drapeaux = luanet.import_type("System.Reflection.BindingFlags")
local Tableau = luanet.import_type("System.Array")

-- Le pont Lua d'Everest plante la premiere fois qu'il croise un programme interne du jeu
-- (il le cherche dans une liste ou il n'est pas), puis marche ensuite : on lit donc deux fois.
local function lire(tableau, i)
    local ok, valeur = pcall(function() return tableau[i] end)
    if ok then return valeur end
    return tableau[i]
end

local function valeur_de(objet, nom)
    for _ = 1, 3 do
        local ok, valeur = pcall(LuaHelpers.GetValue, objet, nom)
        if ok then return valeur end
    end
    return LuaHelpers.GetValue(objet, nom)
end

-- Les objets qui bougent ou changent : eux aussi doivent revenir en arriere.
local MOBILES = {}
for nom in ([[ZipMover CrumblePlatform FallingBlock Spring Refill Booster MoveBlock SwapBlock Cloud
    DashBlock TouchSwitch SwitchGate TempleGate DashSwitch BounceBlock CrushBlock SinkingPlatform
    MovingPlatform StarJumpBlock FlyFeather Bumper CoreModeToggle FloatySpaceBlock Key LockBlock
    Puffer ClutterSwitch DreamBlock TrackSpinner RotateSpinner TriggerSpikes Trapdoor ExitBlock AngryOshiro
    WindController WindTrigger WindAttackTrigger Snowball Seeker TheoCrystal FinalBoss FinalBossMovingBlock BadelineBoost TempleCrackedBlock TempleMirrorPortal SeekerStatue TempleBigEyeball
    CassetteBlock CassetteBlockManager FireBall RisingLava SandwichLava IceBlock FireBarrier]]):gmatch("%S+") do
    MOBILES[nom] = true
end

-- Des objets qui ne disparaissent jamais tant qu'on reste dans la salle.
local ANCRES = {}
for nom in ("Wire Spikes JumpthruPlatform ZipMover CrumblePlatform Refill Spring MoveBlock SwitchGate CrushBlock CrystalStaticSpinner Booster"):gmatch("%S+") do
    ANCRES[nom] = true
end

-- Le nom dans la carte -> les noms dans le jeu (la poussiere, les lames et les etoiles se ressemblent).
for _, genre in ipairs({"TrackSpinner", "RotateSpinner"}) do
    for _, sorte in ipairs({"Dust", "Blade", "Star"}) do MOBILES[sorte .. genre] = true end
end

photos = {}

-- Le jeu recycle ses minuteurs : un minuteur fini va dans une reserve, et resservira ailleurs.
-- Apres un retour en arriere, un minuteur encore utile pourrait aussi se trouver dans la reserve,
-- et deux objets se le disputeraient (une porte ne s'ouvre plus...). On vide donc la reserve.
local reserves = {}
for _, nom in ipairs({"Alarm", "Tween"}) do
    local champ = luanet.ctype(luanet.import_type("Monocle." .. nom)):GetField("cached", luanet.enum(Drapeaux, "Static, NonPublic, Public"))
    if champ then reserves[#reserves + 1] = champ:GetValue(nil) end
end
local function vider_les_reserves()
    for _, reserve in ipairs(reserves) do reserve:Clear() end
end

-- Les ondes de l'oeil geant et les tirs du combat sont recycles aussi : une onde remise en place ne doit pas
-- resservir ailleurs.
local viviers = {}
local function vider_le_vivier()
    if #viviers == 0 then
        local e = valeur_de(Moteur.Pooler, "Pools").Values:GetEnumerator()
        while e:MoveNext() do viviers[#viviers + 1] = lire(e, "Current") end
    end
    for _, vivier in ipairs(viviers) do vivier:Clear() end
end

-- Ceux-la disparaissent pour de bon quand on les casse. Pendant l'exploration on les garde,
-- traversables et invisibles : les remettre d'aplomb devient alors un simple rembobinage.
local FRAGILES = {DashBlock = true}
-- (Dans le vrai jeu, sa disparition fige l'image trois fois, juste apres l'image suivante : on fait pareil.)
local fragiles, sortants, a_retirer, arret_a_venir = {}, nil, nil, false
local function retenir_les_fragiles()
    if arret_a_venir then
        Moteur.FreezeTimer, arret_a_venir = math.max(Moteur.FreezeTimer, 0.05), false
    end
    if sortants.Count == 0 then return end
    for _, entite in ipairs(fragiles) do
        if sortants:Contains(entite) then
            sortants:Remove(entite)
            a_retirer:Remove(entite)
            entite.Collidable, entite.Visible = false, false
            arret_a_venir = true
        end
    end
end

-- Le jeu se fige quelques images a chaque dash. Pendant ces images, on est appele AVANT que
-- le compte a rebours baisse : il faut donc le corriger d'une image.
local fige = false
local function gel_restant()
    if not fige then return Moteur.FreezeTimer end
    return math.max(Moteur.FreezeTimer - Moteur.RawDeltaTime, 0)
end
local function defiger()
    if Moteur.FreezeTimer > 0 then Moteur.FreezeTimer = fige and Moteur.RawDeltaTime or 0 end
end
-- Les monstres de la salle, et les images ou l'un d'eux est sonne (on lui a saute sur la tete).
local betes, sonnes = {}, {}
-- Les interrupteurs tactiles, et les images ou l'un d'eux s'allume (Madeline, Theo ou un monstre l'a touche).
local tactiles, genres_tactiles, allumages, allumes = {}, {}, {}, ""
-- L'oeil geant qui finit le chapitre 5 : l'eclater lance la scene de fin, sans retour en arriere possible.
-- Pendant l'exploration il ne reagit donc pas, on note seulement que Theo l'aurait eclate.
local oeil, theo = nil, nil
-- L'autre Madeline qui la lance en l'air, de place en place (chapitre 7). Elle la tient un instant, comme dans une
-- scene, mais ce n'en est pas une : sauf a la derniere place, d'ou elle l'envoie dans la salle suivante.
local lanceuse, lancers = nil, 0
local function en_lancer()
    return lanceuse ~= nil and valeur_de(lanceuse, "nodeIndex") < lancers
end
local function oeil_eclate()
    return oeil ~= nil and theo ~= nil and theo.Speed.X > 32 and not theo.Hold.IsHeld
        and math.abs(theo.X - oeil.X) < 28 and theo.Y > oeil.Y - 32 and theo.Y - 10 < oeil.Y + 32
end
local function parcourir(liste, action)
    local e = liste:GetEnumerator()
    while e:MoveNext() do action(lire(e, "Current")) end
end

-- copie.lua fabrique des fonctions qui recopient un objet entier d'un coup : c'est ce qui rend tout cela rapide.
dofile(debug.getinfo(1, "S").source:sub(2):gsub("photo%.lua$", "copie.lua") .. "")
local Vite = copie_rapide

-- Un "lot" : tout ce qu'on photographie ensemble.
local function nouveau_lot()
    return {objets = {}, piles = {}, pieces = {}, toutes = {}, connues = {}, entites = {}, tableaux = {}, rangs = {}}
end

local function inscrire_pile(lot, pile)
    lot.objets[#lot.objets + 1], lot.piles[#lot.piles + 1] = pile, pile
end

-- Une "routine" est un petit programme en pause : on note ou il en est.
local function inscrire_routine(lot, routine)
    lot.objets[#lot.objets + 1] = routine
    inscrire_pile(lot, LuaHelpers.GetValue(routine, "enumerators"))
end

-- Les pieces d'un objet qui font avancer ses mouvements. (Le reste, images et sons, ne compte pas.)
local GARDEES = {}
for nom in ("Coroutine Tween Alarm Wiggler StateMachine StaticMover SineWave Shaker Switch Holdable PlayerCollider Follower"):gmatch("%S+") do
    GARDEES[nom] = true
end
local function inscrire_piece(lot, entite, piece, avec_image)
    local sorte = piece:GetType().Name
    if not GARDEES[sorte] and not (avec_image and (sorte == "Sprite" or sorte == "PlayerSprite")) then return end
    -- Le jeu debranche certaines pieces quand elles ont fini : on note a qui elles sont.
    if sorte ~= "StaticMover" then lot.pieces[#lot.pieces + 1] = {entite = entite, piece = piece} end
    if sorte == "Coroutine" then
        inscrire_routine(lot, piece)
    else
        lot.objets[#lot.objets + 1] = piece
        -- Oshiro en colere, le monstre du temple : ou en est-il de sa charge ?
        if sorte == "StateMachine" then inscrire_routine(lot, LuaHelpers.GetValue(piece, "currentCoroutine")) end
    end
end

local function avec_image(genre)
    -- La porte a interrupteurs attend que son icone tourne assez vite : l'icone compte aussi.
    -- Kevin (le gros bloc qui charge), a la fin d'une grimace, demande la suivante : son visage doit suivre.
    -- Le rayon de l'autre Madeline (chapitre 6) ne tue que pendant l'animation du tir, et part de la main de celle-ci.
    return genre == "SwitchGate" or genre == "SeekerStatue" or genre == "CrushBlock" or genre == "FinalBoss" or genre == "FinalBossBeam"
end

local function inscrire_entite(lot, entite)
    local genre = entite:GetType().Name
    lot.entites[#lot.entites + 1] = {entite = entite, genre = genre}
    lot.objets[#lot.objets + 1] = entite
    -- Quand elle porte Theo, le jeu le range ailleurs dans ses listes : a remettre par la grande porte.
    if genre == "TheoCrystal" then lot.rangs[#lot.rangs + 1] = entite end
    -- Une porte de temple s'ouvre en raccourcissant sa boite.
    if genre == "TempleGate" then lot.objets[#lot.objets + 1] = entite.Collider end
    -- Kevin note ses deplacements dans une liste, pour revenir ensuite a sa place.
    if genre == "CrushBlock" then lot.objets[#lot.objets + 1] = LuaHelpers.GetValue(entite, "returnStack") end
    if genre == "TriggerSpikes" then
        -- Chaque pic a son propre retardateur, range dans un tableau.
        local pics = LuaHelpers.GetValue(entite, "spikes")
        if pics ~= nil then lot.tableaux[#lot.tableaux + 1] = pics end
    end
    if genre == "Seeker" then
        -- Le monstre du temple suit un chemin (une liste de points) qu'il recalcule en route.
        local chemin = LuaHelpers.GetValue(entite, "path")
        if chemin ~= nil then lot.objets[#lot.objets + 1] = chemin end
        -- Il tire ses rondes au sort, mais avec une graine fixe : on note ou en est le tirage.
        local de = valeur_de(valeur_de(entite, "random"), "_impl")
        lot.objets[#lot.objets + 1] = de
        lot.tableaux[#lot.tableaux + 1] = valeur_de(valeur_de(de, "_prng"), "_seedArray")
    end
    parcourir(entite.Components, function(piece)
        lot.toutes[#lot.toutes + 1], lot.connues[piece] = piece, true
        inscrire_piece(lot, entite, piece, avec_image(genre))
    end)
end

-- Les programmes en pause sont empiles : chaque etage de la pile est un objet a photographier aussi.
local function inscrire_etapes(piles, lot)
    for _, pile in ipairs(piles) do
        if pile.Count > 0 then
            local etapes = pile:ToArray()
            for i = 0, etapes.Length - 1 do
                local etape = lire(etapes, i)
                lot.objets[#lot.objets + 1] = etape
                -- Everest emballe certaines etapes dans un "Flattened", qui contient lui-meme une pile.
                if etape:GetType().Name == "Flattened" then
                    local dedans = LuaHelpers.GetValue(etape, "enums")
                    lot.objets[#lot.objets + 1] = dedans
                    inscrire_etapes({dedans}, lot)
                end
            end
        end
    end
end

-- Prepare un lot : ses objets, un double vide de chacun, et la fonction qui recopie chacun.
local function doubler(lot)
    local doubles, d_entites, d_pieces = {}, {}, {}
    local double_de = {}
    for i, objet in ipairs(lot.objets) do
        doubles[i] = Vite.vierge(objet)
        double_de[objet] = doubles[i]
    end
    for i, fiche in ipairs(lot.entites) do d_entites[i] = double_de[fiche.entite] end
    for i, x in ipairs(lot.pieces) do d_pieces[i] = double_de[x.piece] end
    return {doubles = Vite.objets(doubles), entites = Vite.objets(d_entites), pieces = Vite.objets(d_pieces), liste_entites = d_entites, liste_pieces = d_pieces}
end
local function preparer(lot)
    local fonctions, entites, pieces = {}, {}, {}
    for i, objet in ipairs(lot.objets) do fonctions[i] = Vite.copieur(objet) end
    for i, fiche in ipairs(lot.entites) do entites[i] = fiche.entite end
    for i, x in ipairs(lot.pieces) do pieces[i] = x.piece end
    lot.t_objets, lot.t_fonctions = Vite.objets(lot.objets), Vite.fonctions(fonctions)
    lot.t_entites, lot.t_pieces, lot.t_toutes = Vite.objets(entites), Vite.objets(pieces), Vite.objets(lot.toutes)
end

-- Pendant le passage d'une salle a l'autre, les objets de l'ancienne sont encore la : on ne les veut pas.
local function est_d_ici(entite, salle)
    local origine = entite.SourceId.Level
    return origine == nil or origine == "" or origine == salle
end

-- La grosse boule de neige du chapitre 4 et le monstre qui sort d'une statue (chapitre 5)
-- n'existent qu'apres le passage de Madeline. Pareil pour les tirs et les rayons de l'autre Madeline (chapitre 6).
local TARDIFS = {"Snowball", "Seeker", "TempleBigEyeballShockwave", "FinalBossShot", "FinalBossBeam"}
local base      -- ce qu'on recense au debut de la salle (voir plus bas)
local listes_du_jeu, a_chercher = {}, nil
local function preparer_les_tardifs(niveau)
    -- Le jeu tient a jour la liste des objets de certaines sortes ; pour les autres il faut tout parcourir.
    listes_du_jeu, a_chercher = {}, nil
    if lanceuse ~= nil then a_chercher = {BadelineDummy = true} return end      -- son image, pendant qu'elle lance
    local listes = niveau.Tracker.Entities
    for _, genre in ipairs(TARDIFS) do
        local sorte = luanet.ctype(luanet.import_type("Celeste." .. genre))
        if listes:ContainsKey(sorte) then
            listes_du_jeu[#listes_du_jeu + 1] = listes:get_Item(sorte)
        else
            a_chercher = a_chercher or {}
            a_chercher[genre] = true
        end
    end
end
local function venus_apres(niveau, p)
    local venus = {}
    for _, liste in ipairs(listes_du_jeu) do
        for i = 0, liste.Count - 1 do
            local entite = lire(liste, i)
            if not p.connus[entite] then venus[#venus + 1] = entite end
        end
    end
    if a_chercher and p.surprise ~= "duel" then
        -- (tout parcourir prend un dixieme de seconde : quand on n'attend que l'image de l'autre Madeline, on ne le fait
        -- que si le nombre d'objets de la salle a change)
        local nombre = niveau.Entities.Count
        if lanceuse ~= nil and p.nombres[nombre] then return venus end
        parcourir(niveau.Entities, function(entite)
            if a_chercher[entite:GetType().Name] and not p.connus[entite] then venus[#venus + 1] = entite end
        end)
        if #venus == 0 then p.nombres[nombre] = true end
    end
    return venus
end

-- Un bloc volant qui se casse laisse des debris, qu'il ramasse lui-meme deux secondes plus tard. Si on revient en
-- arriere entre les deux, plus personne ne les ramasse : au bout de mille essais il y en a des centaines, qui
-- rebondissent partout, et le jeu tombe a quinze images par seconde. On fait donc le menage nous-memes.
local MIETTES = {Debris = true}
local function balayer(niveau)
    if niveau.Entities.Count <= base.nombre + 12 then return end
    local miettes = {}
    parcourir(niveau.Entities, function(entite)
        if MIETTES[entite:GetType().Name] and not base.anciens[entite] then miettes[#miettes + 1] = entite end
    end)
    for _, entite in ipairs(miettes) do niveau:Remove(entite) end
    if #miettes > 0 then niveau.Entities:UpdateLists() end
    -- (ce qui reste est venu pour de bon : inutile de le recompter a chaque fois)
    base.nombre = math.max(base.nombre, niveau.Entities.Count)
end

-- La premiere plume ajoute a Madeline une lueur et deux sons. Les ajouter d'avance evite d'avoir a les
-- retirer a chaque retour en arriere.
local Lueur, Son = require("#Celeste.BloomPoint"), require("#Celeste.SoundSource")
local Point = require("#Microsoft.Xna.Framework.Vector2")
local function preparer_les_plumes(joueur)
    if valeur_de(joueur, "starFlyBloom") ~= nil then return end
    local lueur, vol, alerte_vol = Lueur(Point(0, -6), 0, 16), Son(), Son()
    lueur.Visible = false
    vol.DisposeOnTransition, alerte_vol.DisposeOnTransition = false, false
    for nom, piece in pairs({starFlyBloom = lueur, starFlyLoopSfx = vol, starFlyWarningSfx = alerte_vol}) do
        joueur:Add(piece)
        LuaHelpers.SetValue(joueur, nom, piece)
    end
end

local Plateforme = luanet.ctype(luanet.import_type("Celeste.Platform"))

-- Des pics poses sur un bloc partent avec lui : ils ne peuvent pas servir de repere.
local function accroche_a_un_bloc(entite)
    local bloc = false
    parcourir(entite.Components, function(piece)
        if piece:GetType().Name == "StaticMover" and piece.Platform ~= nil then bloc = true end
    end)
    return bloc
end

-- Au debut de la salle, une seule fois : la liste de tout ce qui doit pouvoir revenir en arriere.
local function recenser(niveau, joueur, tout)
    local ici = niveau.Session.Level
    base = nouveau_lot()
    base.surprise = false
    local objets = base.objets
    local plumes = LuaHelpers.GetEntity("FlyFeather") ~= nil
    if plumes then preparer_les_plumes(joueur) end
    objets[1], objets[2] = joueur, joueur.StateMachine
    inscrire_routine(base, LuaHelpers.GetValue(joueur.StateMachine, "currentCoroutine"))
    if plumes then objets[#objets + 1] = joueur.Sprite end      -- c'est la fin d'une animation qui lance le vol
    -- Les cles et les fraises qui la suivent.
    objets[#objets + 1] = joueur.Leader.Followers
    local suiveurs = {}
    parcourir(joueur.Leader.Followers, function(suiveur) suiveurs[#suiveurs + 1] = suiveur end)

    fragiles, betes, tactiles, genres_tactiles, oeil, theo, lanceuse = {}, {}, {}, {}, nil, nil, nil
    sortants = LuaHelpers.GetValue(niveau.Entities, "removing")
    a_retirer = LuaHelpers.GetValue(niveau.Entities, "toRemove")
    base.entrants, base.a_ajouter = LuaHelpers.GetValue(niveau.Entities, "adding"), LuaHelpers.GetValue(niveau.Entities, "toAdd")
    base.connus = {}
    base.nombre, base.anciens = niveau.Entities.Count, {}
    local retenues = {}
    local function retenir(entite)
        if base.connus[entite] then return end
        base.connus[entite], retenues[#retenues + 1] = true, entite
    end
    parcourir(niveau.Entities, function(entite)
        local genre = entite:GetType().Name
        if MIETTES[genre] then base.anciens[entite] = true end
        -- (le chef d'orchestre des blocs de cassette suit Madeline partout : il n'est d'aucune salle)
        if genre ~= "CassetteBlockManager" and not est_d_ici(entite, ici) then return end
        if ANCRES[genre] and not base.ancre and not accroche_a_un_bloc(entite) then base.ancre = entite end
        -- Le jeu endort les cristaux loin de Madeline, et ne les reveille que trois a cinq images apres son
        -- arrivee : sans leur etat, un cristal tout proche serait inoffensif juste apres un retour en arriere.
        if genre == "CrystalStaticSpinner" or genre == "DustStaticSpinner" then objets[#objets + 1] = entite end
        if genre == "TouchSwitch" or genre == "TempleCrackedBlock" or genre == "DashBlock" then
            tactiles[#tactiles + 1], genres_tactiles[entite] = entite, genre
        end
        if genre == "TheoCrystal" then theo = entite end
        if genre == "TempleBigEyeball" then oeil, entite.Collidable = entite, false end
        if genre == "Seeker" then betes[#betes + 1] = LuaHelpers.GetValue(entite, "State") end
        if FRAGILES[genre] then fragiles[#fragiles + 1] = entite end
        -- (beaucoup de blocs etoiles ne bougent jamais : inutile de les photographier)
        if tout and MOBILES[genre] and not (genre == "StarJumpBlock" and not valeur_de(entite, "sinks")) then
            retenir(entite)
            if genre == "WindAttackTrigger" or genre == "SeekerStatue" or genre == "TempleBigEyeball" then base.surprise = true end
            if genre == "FinalBoss" then base.surprise = "duel" end
            if genre == "BadelineBoost" then
                base.surprise, lanceuse, lancers = "lancers", entite, LuaHelpers.GetValue(entite, "nodes").Length
            end
        end
    end)
    for _, suiveur in ipairs(suiveurs) do
        if tout and suiveur.Entity ~= nil and not est_d_ici(suiveur.Entity, ici) then
            retenir(suiveur.Entity)
        elseif not (suiveur.Entity ~= nil and base.connus[suiveur.Entity]) then
            objets[#objets + 1] = suiveur
        end
    end
    -- Ce qui est accroche a une plateforme (pics, ressorts) voyage avec elle : on le garde aussi.
    for i = 1, #retenues do
        local accroches = Plateforme:IsInstanceOfType(retenues[i]) and valeur_de(retenues[i], "staticMovers")
        if accroches then
            parcourir(accroches, function(accroche)
                if accroche.Entity ~= nil then retenir(accroche.Entity) end
            end)
        end
    end
    for _, entite in ipairs(retenues) do inscrire_entite(base, entite) end
    -- (duel : c'est la camera qui decide si un tir a fini sa course ; lancers : elle meurt si elle en sort par en bas)
    if base.surprise == "duel" or base.surprise == "lancers" then
        objets[#objets + 1] = niveau.Camera
    end
    if base.surprise then preparer_les_tardifs(niveau) end
    preparer(base)
    base.photos = {[0] = doubler(base), [1] = doubler(base)}
end

-- Les pieces ajoutees a un objet depuis le recensement (l'animation d'une porte qui s'ouvre...).
local function nombre_en_plus()
    return Vite.pieces_en_tout:Invoke(base.t_entites) - Vite.attachees:Invoke(base.t_toutes)
end
local function chaque_piece_en_plus(action)
    for _, fiche in ipairs(base.entites) do
        local trouvees = {}
        parcourir(fiche.entite.Components, function(piece)
            if not base.connues[piece] then trouvees[#trouvees + 1] = piece end
        end)
        for _, piece in ipairs(trouvees) do action(fiche, piece) end
    end
end

-- tout = true : photographie aussi les objets mobiles
function photo(nom, tout)
    local niveau = LuaHelpers.GetLevel()
    local joueur = LuaHelpers.GetEntity("Player")
    if nom == 0 then recenser(niveau, joueur, tout) end
    local p = {niveau = niveau, joueur = joueur, salle = niveau.Session.Level, gel = gel_restant(),
               temps = niveau.TimeActive, temps_brut = niveau.RawTimeActive, profondeur = joueur.Depth,
               boite = joueur.Collider, vent = niveau.Wind,
               arret = arret_a_venir,
               vitesse = Moteur.TimeRate,       -- le temps ralentit quand un monstre charge
               connus = base.connus, surprise = base.surprise, venus = {}, nombres = {}, extras = {}, tableaux = {}, rangs = {}}
    if base.surprise == "duel" or base.surprise == "lancers" then p.verrou, p.decalage = niveau.CameraLockMode, niveau.CameraOffset end
    -- Ce qui n'etait pas la au recensement : pieces en plus, tirs, etages des programmes en pause.
    local lot = nouveau_lot()
    p.nombre_en_plus = nombre_en_plus()
    if p.nombre_en_plus ~= 0 then
        chaque_piece_en_plus(function(fiche, piece)
            p.extras[piece] = true
            inscrire_piece(lot, fiche.entite, piece, avec_image(fiche.genre))
        end)
    end
    if base.surprise then
        for _, entite in ipairs(venus_apres(niveau, p)) do
            p.venus[entite] = true
            inscrire_entite(lot, entite)
            lot.entites[#lot.entites].nombre = entite.Components.Count
        end
    end
    inscrire_etapes(base.piles, lot)
    inscrire_etapes(lot.piles, lot)
    preparer(lot)
    p.lot, p.doubles = lot, doubler(lot)
    for _, source in ipairs({base, lot}) do
        for _, vrai in ipairs(source.tableaux) do p.tableaux[#p.tableaux + 1] = {vrai = vrai, copie = LuaHelpers.InvokeMethod(vrai, "Clone")} end
        for _, entite in ipairs(source.rangs) do p.rangs[#p.rangs + 1] = {entite = entite, rang = entite.Tag, profondeur = entite.Depth} end
    end
    Vite.copier_tout:Invoke(base.t_objets, base.photos[nom].doubles, base.t_fonctions)
    Vite.copier_tout:Invoke(lot.t_objets, p.doubles.doubles, lot.t_fonctions)
    photos[nom] = p
end

function rembobine(nom)
    local p = photos[nom]
    local niveau = LuaHelpers.GetLevel()
    -- Madeline a change de salle : la photo n'a plus de sens, le bot rechargera.
    if niveau == nil or niveau.Session.Level ~= p.salle or niveau.Transitioning then return end
    if base.ancre and base.ancre.Scene == nil then return end
    if not niveau:Equals(p.niveau) then return end      -- meme salle, mais le chapitre a ete recharge
    local lot, avant = p.lot, base.photos[nom]
    balayer(niveau)
    if p.surprise then
        local en_trop = 0
        for _, entite in ipairs(venus_apres(niveau, p)) do
            if not p.venus[entite] then niveau:Remove(entite) en_trop = en_trop + 1 end
        end
        if en_trop > 0 then niveau.Entities:UpdateLists() end
        vider_le_vivier()
    end
    -- Les objets partis reviennent, ceux qui sont arrives depuis repartent.
    if sortants.Count > 0 then
        for _, liste in ipairs({{base.entites, avant.liste_entites}, {lot.entites, p.doubles.liste_entites}}) do
            for i, fiche in ipairs(liste[1]) do     -- elle allait partir : on l'en empeche
                if liste[2][i].Scene ~= nil and sortants:Contains(fiche.entite) then
                    sortants:Remove(fiche.entite)
                    a_retirer:Remove(fiche.entite)
                end
            end
        end
    end
    local premiere = Vite.autre_scene:Invoke(base.t_entites, avant.entites)
    if premiere >= 0 then
        for i = premiere + 1, #base.entites do
            local entite, la, etait_la = base.entites[i].entite, base.entites[i].entite.Scene, avant.liste_entites[i].Scene
            if etait_la ~= nil and la == nil then
                p.niveau:Add(entite)
            elseif etait_la == nil and la ~= nil then
                niveau:Remove(entite)
            end
        end
    end
    if base.entrants.Count > 0 then
        for i, fiche in ipairs(base.entites) do
            if avant.liste_entites[i].Scene == nil and base.entrants:Contains(fiche.entite) then
                base.entrants:Remove(fiche.entite)
                base.a_ajouter:Remove(fiche.entite)
            end
        end
    end
    for _, fiche in ipairs(lot.entites) do
        if fiche.entite.Scene == nil then p.niveau:Add(fiche.entite) end
    end
    -- Pareil pour leurs pieces.
    premiere = Vite.autre_entite:Invoke(base.t_pieces, avant.pieces)
    if premiere >= 0 then
        for i = premiere + 1, #base.pieces do
            local x = base.pieces[i]
            local ici, etait_ici = x.piece.Entity, avant.liste_pieces[i].Entity
            if etait_ici ~= nil and ici == nil then x.entite:Add(x.piece) end
            if etait_ici == nil and ici ~= nil then ici:Remove(x.piece) end
        end
    end
    for _, x in ipairs(lot.pieces) do
        if x.piece.Entity == nil then x.entite:Add(x.piece) end
    end
    if nombre_en_plus() ~= p.nombre_en_plus then
        chaque_piece_en_plus(function(fiche, piece)
            if not p.extras[piece] then fiche.entite:Remove(piece) end
        end)
    end
    -- Dans un bloc de reve, Madeline passe devant le decor : on lui rend sa place dans la file.
    if p.joueur.Depth ~= p.profondeur then p.joueur.Depth = p.profondeur end
    -- Debout ou accroupie, elle n'a pas la meme boite : le jeu doit la rattacher lui-meme.
    p.joueur.Collider = p.boite
    for _, x in ipairs(p.rangs) do
        if x.entite.Tag ~= x.rang then x.entite.Tag = x.rang end
        if x.entite.Depth ~= x.profondeur then x.entite.Depth = x.profondeur end
    end
    -- Et toutes les variables, d'un seul coup.
    Vite.copier_tout:Invoke(avant.doubles, base.t_objets, base.t_fonctions)
    Vite.copier_tout:Invoke(p.doubles.doubles, lot.t_objets, lot.t_fonctions)
    for _, x in ipairs(p.tableaux) do Tableau.Copy(x.copie, x.vrai, x.vrai.Length) end
    -- Le jeu se fige quelques images a chaque dash : on remet aussi cet arret en cours.
    Moteur.FreezeTimer, Moteur.TimeRate, arret_a_venir = p.gel, p.vitesse, p.arret
    niveau.TimeActive, niveau.RawTimeActive, niveau.Wind = p.temps, p.temps_brut, p.vent
    if p.verrou ~= nil then niveau.CameraLockMode, niveau.CameraOffset = p.verrou, p.decalage end
    vider_les_reserves()
end

-- Bouche une mauvaise sortie avec un mur invisible (seulement pendant la recherche).
local Mur = require("#Celeste.InvisibleBarrier")
local Vector2 = require("#Microsoft.Xna.Framework.Vector2")
function murer(x, y, large, haut)
    LuaHelpers.GetLevel():Add(Mur(Vector2(x, y), large, haut))
end

-- Ecrit la cause complete d'une erreur dans le journal du jeu, puis laisse l'erreur remonter.
local function avec_journal(nom, fonction)
    return function(...)
        local lieu
        local ok, erreur = xpcall(fonction, function(e) lieu = debug.traceback("", 2) return e end, ...)
        if ok then return end
        local detail = tostring(erreur)
        pcall(function() if erreur.InnerException ~= nil then detail = tostring(erreur.InnerException) end end)
        Journal.Log(Info, "photo", "erreur dans " .. nom .. " : " .. detail .. lieu)
        -- Un petit fichier previent le bot : cet essai ne vaut rien, il faut le refaire.
        if alerte then
            local deja = io.open(alerte, "r")       -- la premiere erreur explique les suivantes
            if deja then deja:close() error(erreur, 0) end
            local fichier = io.open(alerte, "w")
            if fichier then fichier:write(nom .. " : " .. detail) fichier:close() end
        end
        error(erreur, 0)
    end
end
photo = avec_journal("photo", photo)
rembobine = avec_journal("rembobine", rembobine)
murer = avec_journal("murer", murer)

-- Le programme d'une fournee d'essais : a telle image, prendre ou remettre telle photo.
-- Il est suivi par le jeu lui-meme (appeler EvalLua a chaque essai coute 13 images de jeu).
local etapes, compteur, fin, temoin, perdu = nil, 0, 0, nil, false
local fournees = 0
function programmer(liste, total, tout, fichier)
    -- Lua garde en memoire tout ce qu'il a touche dans le jeu : on fait le menage de temps en temps.
    fournees = fournees + 1
    if fournees % 40 == 0 then collectgarbage() end
    etapes, compteur, fin, temoin, morts, perdu, sonnes = {}, 0, total, fichier, {}, false, {}
    allumages, allumes = {}, ""
    for _, e in ipairs(liste) do
        local place, action, numero = e[1], e[2], e[3]
        etapes[place] = function()
            if action == "photo" then photo(numero, tout) end
            if action == "rembobine" then rembobine(numero) else defiger() end
        end
    end
end

-- Appele avant chaque vrai trajet : plus aucun rembobinage ne doit s'en meler.
function oublier()
    etapes, arret_a_venir = nil, false
    vider_les_reserves()
    nombre_de_reserves = #reserves
    -- Si l'essai precedent s'est arrete en plein dash, le jeu etait fige : le chapitre
    -- recharge demarrerait quelques images trop tard.
    Moteur.FreezeTimer, Moteur.TimeRate = 0, 1
end

function chaque_image(en_arret)
    if etapes == nil then return end
    fige, compteur = en_arret, compteur + 1
    if #fragiles > 0 then retenir_les_fragiles() end
    local etape = etapes[compteur]
    for _, bete in ipairs(betes) do
        local etat = bete.State
        if etat == 4 or etat == 6 then sonnes[#sonnes + 1] = compteur break end
    end
    if #tactiles > 0 or oeil then
        local liste = {}
        if oeil_eclate() then liste[1] = "-1,-1" end
        for _, t in ipairs(tactiles) do
            -- (un bloc fissure ou a dasher, lui, n'arrete plus personne une fois casse)
            local fait
            if genres_tactiles[t] == "TouchSwitch" then fait = t.Switch.Activated else fait = not t.Collidable end
            if fait then liste[#liste + 1] = string.format("%d,%d", t.X, t.Y) end
        end
        local texte = table.concat(liste, ";")
        if texte ~= allumes then allumes, allumages[#allumages + 1] = texte, compteur .. ":" .. texte end
    end
    -- Une scene parlee a commence, ou Madeline a change de salle : rembobiner ferait planter le jeu.
    -- On ne touche plus a rien, le bot jettera la fin du lot.
    if etape and photos[0] and (photos[0].joueur.StateMachine.State == 11 and not en_lancer()
                                or LuaHelpers.GetLevel().Session.Level ~= photos[0].salle) then perdu = true end
    if etape and not perdu then pcall(etape) end
    fige = false
    if compteur >= fin then
        etapes = nil
        -- Le temoin : la preuve que le programme a ete suivi jusqu'au bout.
        local fichier = io.open(temoin, "w")
        if fichier then fichier:write(compteur, "\n", table.concat(morts, " "), "\n", table.concat(sonnes, " "),
                                   "\n", table.concat(allumages, " ")) fichier:close() end
    end
end

-- Pendant l'exploration, le jeu veut parfois tuer Madeline : on note l'image, et elle continue.
-- (Le bot saura ainsi ce qui tue sans connaitre chaque piege.) En vrai trajet, on ne change rien.
function meurt(suite, joueur, direction, malgre, compter)
    if etapes ~= nil then
        if morts[#morts] ~= compteur + 1 then morts[#morts + 1] = compteur + 1 end
        return nil
    end
    local corps = suite:Invoke(joueur, direction, malgre, compter)
    return corps
end

if not crochet_mort then
    luanet.load_assembly("MMHOOK_Celeste")
    luanet.import_type("On.Celeste.Player").add_Die(function(...) local corps = meurt(...) return corps end)
    crochet_mort = true
end

-- Un mur casse jette une centaine de debris qui rebondissent partout. Apres quelques retours en arriere il y en
-- aurait des milliers, et le jeu ramperait : pendant l'exploration ils disparaissent aussitot (ils ne touchent personne).
function debris(suite, morceau)
    if etapes ~= nil then morceau:RemoveSelf() else suite:Invoke(morceau) end
end
if not crochet_debris then
    luanet.load_assembly("MMHOOK_Celeste")
    luanet.import_type("On.Celeste.Debris").add_Update(function(...) debris(...) end)
    crochet_debris = true
end

if not crochet_pose then
    luanet.load_assembly("Celeste")
    local Evenements = luanet.import_type("Celeste.Mod.Everest+Events+Level")
    -- Ces deux evenements couvrent toutes les images, meme quand le jeu est fige.
    Evenements.add_OnAfterUpdate(function() chaque_image(false) end)
    Evenements.add_OnAfterFreezeFrameUpdate(function() chaque_image(true) end)
    crochet_pose = true
end
