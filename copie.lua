-- Fabrique, DANS le jeu, de petites fonctions qui recopient d'un coup toutes les variables d'un objet.
-- Passer par Lua pour lire chaque variable prend des millisecondes ; ces fonctions-la, quelques microsecondes.
-- photo.lua s'en sert pour photographier et rembobiner une salle pleine d'objets.
if copie_rapide then return end
luanet.load_assembly("System.Private.CoreLib")
luanet.load_assembly("Celeste")
local Genre = luanet.import_type("System.Type")
local Methode = luanet.import_type("System.Reflection.Emit.DynamicMethod")
local Op = luanet.import_type("System.Reflection.Emit.OpCodes")
local Tableau = luanet.import_type("System.Array")
local Neuf = luanet.import_type("System.Runtime.CompilerServices.RuntimeHelpers")
local Drapeaux = luanet.import_type("System.Reflection.BindingFlags")
local a_cet_etage = luanet.enum(Drapeaux, "Instance, Public, NonPublic, DeclaredOnly")
local partout = luanet.enum(Drapeaux, "Instance, Public, NonPublic")

local OBJET, OBJETS = Genre.GetType("System.Object"), Genre.GetType("System.Object[]")
local RIEN, ENTIER, GENRE = Genre.GetType("System.Void"), Genre.GetType("System.Int32"), Genre.GetType("System.Type")
local COPIE = Genre.GetType("System.Action`2[System.Object,System.Object]")
local module = luanet.ctype(luanet.import_type("Celeste.Player")).Module

local function tableau(genre, liste)
    local t = Tableau.CreateInstance(genre, #liste)
    for i, x in ipairs(liste) do t:SetValue(x, i - 1) end
    return t
end

local fabriquer = luanet.ctype(Methode):GetMethod("CreateDelegate", tableau(GENRE, {GENRE}))
local function fonction(nom, retour, entrees, forme, ecrire)
    local m = Methode(nom, retour, tableau(GENRE, entrees), module, true)
    local il = m:GetILGenerator()
    ecrire(il)
    return fabriquer:Invoke(m, tableau(OBJET, {forme}))
end

-- Une fonction "pour i de 0 a n-1" sur le premier tableau recu ; corps(il) agit sur la case du compteur (local 0).
local function boucle(il, corps)
    local debut, test = il:DefineLabel(), il:DefineLabel()
    il:Emit(Op.Ldc_I4_0) il:Emit(Op.Stloc_0)
    il:Emit(Op.Br, test)
    il:MarkLabel(debut)
    corps(il)
    il:Emit(Op.Ldloc_0) il:Emit(Op.Ldc_I4_1) il:Emit(Op.Add) il:Emit(Op.Stloc_0)
    il:MarkLabel(test)
    il:Emit(Op.Ldloc_0) il:Emit(Op.Ldarg_0) il:Emit(Op.Ldlen) il:Emit(Op.Conv_I4)
    il:Emit(Op.Blt, debut)
end

local copieurs = {}
local cloner = OBJET.Assembly:GetType("System.Array"):GetMethod("Clone")

-- D'un cristal ou d'une poussiere, seulement ceci : le reste est son decor, qu'il refabriquerait a chaque retour.
-- (sa place compte aussi : certains sont accroches a un bloc qui bouge)
local UTILES = {Collidable = true, Visible = true, Position = true, ["<Scene>k__BackingField"] = true}
local SEULEMENT = {["Celeste.CrystalStaticSpinner"] = UTILES, ["Celeste.DustStaticSpinner"] = UTILES}

-- La fonction de copie de cette sorte d'objet : f(de, vers).
local function copieur(t)
    local nom = t.FullName
    if copieurs[nom] then return copieurs[nom] end
    -- Une pile ou une liste range ses elements dans un tableau : il faut aussi copier ce tableau.
    local interne = (nom:find("^System.Collections.Generic.Stack`1") and "_array") or (nom:find("^System.Collections.Generic.List`1") and "_items")
    copieurs[nom] = fonction("copie_" .. t.Name, RIEN, {OBJET, OBJET}, COPIE, function(il)
        -- Une "structure" rangee dans une boite s'ouvre autrement qu'un objet : s'y tromper fait planter le jeu.
        local ouvrir, sorte = Op.Castclass, t
        if t.IsValueType then ouvrir, sorte = Op.Unbox, t:MakeByRefType() end
        il:DeclareLocal(sorte) il:DeclareLocal(sorte)
        il:Emit(Op.Ldarg_0) il:Emit(ouvrir, t) il:Emit(Op.Stloc_0)
        il:Emit(Op.Ldarg_1) il:Emit(ouvrir, t) il:Emit(Op.Stloc_1)
        local etage = t         -- Player herite de Actor, qui herite de Entity : chaque etage a ses variables
        while etage ~= nil and etage.FullName ~= "System.Object" do
            local champs = etage:GetFields(a_cet_etage)
            for i = 0, champs.Length - 1 do
                if not SEULEMENT[nom] or SEULEMENT[nom][champs[i].Name] then
                    il:Emit(Op.Ldloc_1) il:Emit(Op.Ldloc_0)
                    il:Emit(Op.Ldfld, champs[i])
                    if champs[i].Name == interne then
                        il:Emit(Op.Callvirt, cloner) il:Emit(Op.Castclass, champs[i].FieldType)
                    end
                    il:Emit(Op.Stfld, champs[i])
                end
            end
            etage = etage.BaseType
        end
        il:Emit(Op.Ret)
    end)
    return copieurs[nom]
end

-- Un double vide de l'objet, de la meme sorte.
local function vierge(objet)
    return Neuf.GetUninitializedObject(objet:GetType())
end

local COPIES = COPIE:MakeArrayType()
local a_n = "System.Action`3[System.Object[],System.Object[],System.Action`2[System.Object,System.Object][]]"
-- copier_tout(de, vers, fonctions) : la meme chose pour toute une liste d'objets.
local copier_tout = fonction("copier_tout", RIEN, {OBJETS, OBJETS, COPIES}, Genre.GetType(a_n), function(il)
    il:DeclareLocal(ENTIER)
    boucle(il, function()
        il:Emit(Op.Ldarg_2) il:Emit(Op.Ldloc_0) il:Emit(Op.Ldelem_Ref)
        il:Emit(Op.Ldarg_0) il:Emit(Op.Ldloc_0) il:Emit(Op.Ldelem_Ref)
        il:Emit(Op.Ldarg_1) il:Emit(Op.Ldloc_0) il:Emit(Op.Ldelem_Ref)
        il:Emit(Op.Callvirt, COPIE:GetMethod("Invoke"))
    end)
    il:Emit(Op.Ret)
end)

local Entite, Piece = luanet.ctype(luanet.import_type("Monocle.Entity")), luanet.ctype(luanet.import_type("Monocle.Component"))
local compare = Genre.GetType("System.Func`3[System.Object[],System.Object[],System.Int32]")
-- La premiere place ou "propriete" n'est pas la meme dans les deux listes, ou -1.
local function chercheur(nom, genre, propriete)
    local lire = genre:GetProperty(propriete, partout):GetGetMethod(true)
    return fonction(nom, ENTIER, {OBJETS, OBJETS}, compare, function(il)
        il:DeclareLocal(ENTIER)
        boucle(il, function()
            local pareil = il:DefineLabel()
            il:Emit(Op.Ldarg_0) il:Emit(Op.Ldloc_0) il:Emit(Op.Ldelem_Ref) il:Emit(Op.Castclass, genre) il:Emit(Op.Callvirt, lire)
            il:Emit(Op.Ldarg_1) il:Emit(Op.Ldloc_0) il:Emit(Op.Ldelem_Ref) il:Emit(Op.Castclass, genre) il:Emit(Op.Callvirt, lire)
            il:Emit(Op.Beq, pareil)
            il:Emit(Op.Ldloc_0) il:Emit(Op.Ret)
            il:MarkLabel(pareil)
        end)
        il:Emit(Op.Ldc_I4_M1) il:Emit(Op.Ret)
    end)
end

local compte = Genre.GetType("System.Func`2[System.Object[],System.Int32]")
-- Combien de pieces sont encore attachees a leur objet.
local attachees = fonction("attachees", ENTIER, {OBJETS}, compte, function(il)
    il:DeclareLocal(ENTIER) il:DeclareLocal(ENTIER)
    il:Emit(Op.Ldc_I4_0) il:Emit(Op.Stloc_1)
    boucle(il, function()
        local seule = il:DefineLabel()
        il:Emit(Op.Ldarg_0) il:Emit(Op.Ldloc_0) il:Emit(Op.Ldelem_Ref) il:Emit(Op.Castclass, Piece)
        il:Emit(Op.Callvirt, Piece:GetProperty("Entity", partout):GetGetMethod(true))
        il:Emit(Op.Brfalse, seule)
        il:Emit(Op.Ldloc_1) il:Emit(Op.Ldc_I4_1) il:Emit(Op.Add) il:Emit(Op.Stloc_1)
        il:MarkLabel(seule)
    end)
    il:Emit(Op.Ldloc_1) il:Emit(Op.Ret)
end)
-- Combien de pieces ont ces objets en tout.
local pieces_en_tout = fonction("pieces_en_tout", ENTIER, {OBJETS}, compte, function(il)
    il:DeclareLocal(ENTIER) il:DeclareLocal(ENTIER)
    il:Emit(Op.Ldc_I4_0) il:Emit(Op.Stloc_1)
    local pieces = Entite:GetProperty("Components", partout):GetGetMethod(true)
    boucle(il, function()
        il:Emit(Op.Ldloc_1)
        il:Emit(Op.Ldarg_0) il:Emit(Op.Ldloc_0) il:Emit(Op.Ldelem_Ref) il:Emit(Op.Castclass, Entite)
        il:Emit(Op.Callvirt, pieces)
        il:Emit(Op.Callvirt, pieces.ReturnType:GetProperty("Count", partout):GetGetMethod(true))
        il:Emit(Op.Add) il:Emit(Op.Stloc_1)
    end)
    il:Emit(Op.Ldloc_1) il:Emit(Op.Ret)
end)

copie_rapide = {
    copieur = function(objet) return copieur(objet:GetType()) end, vierge = vierge,
    objets = function(liste) return tableau(OBJET, liste) end,
    fonctions = function(liste) return tableau(COPIE, liste) end,
    copier_tout = copier_tout, attachees = attachees, pieces_en_tout = pieces_en_tout,
    autre_scene = chercheur("autre_scene", Entite, "Scene"), autre_entite = chercheur("autre_entite", Piece, "Entity"),
}
