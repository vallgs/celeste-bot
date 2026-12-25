-- Pour verifier la copie du mini-jeu : l'ouvrir directement a une salle, et noter ou est Madeline a chaque image.
local Moteur = require('#Monocle.Engine')
local Mini = luanet.import_type("Celeste.Pico8.Emulator")
local Drapeaux = luanet.import_type("System.Reflection.BindingFlags")
local partout = luanet.enum(Drapeaux, "Instance, Public, NonPublic")
local GetType = luanet.ctype(luanet.import_type("System.Object")):GetMethod("GetType")

local function lire(objet, nom)
    local t = objet:GetType()
    while t do
        local champ = t:GetField(nom, partout)
        if champ then return champ:GetValue(objet) end
        t = t.BaseType
    end
end

local tout

function mini_ouvrir(x, y)
    tout = mini_tout
    Moteur.Scene = Mini(Moteur.Scene, x, y)
    mini_notes = {}
end

function mini_noter()
    local s = Moteur.Scene
    local ok, ligne = pcall(function()
        local jeu = lire(s, "game")
        local l = tostring(lire(s, "gameActive")) .. " " .. tostring(lire(s, "skipFrame")) .. " " .. tostring(lire(s, "gameFrame")) .. " " .. tostring(lire(s, "gameDelay"))
        if not jeu then return l .. " rien" end
        local room = lire(jeu, "room")
        l = l .. " salle " .. tostring(room and (room.X + room.Y * 8)) .. " gel " .. tostring(lire(jeu, "freeze")) .. " max " .. tostring(lire(jeu, "max_djump"))
        local objets = lire(jeu, "objects")
        for i = 0, objets.Count - 1 do
            local o = objets[i]
            if o then
                local nom = o:GetType().Name
                if tout and nom == "fall_floor" then
                    l = l .. " [" .. i .. " bloc " .. tostring(lire(o, "state")) .. " " .. tostring(lire(o, "delay")) .. " " .. tostring(lire(o, "collideable")) .. "]"
                end
                if nom == "player" or nom == "player_spawn" or nom == "orb" then
                    local v = lire(o, "spd")
                    l = l .. string.format(" %s %d %.4f %.4f %.4f %.4f", nom, i, lire(o, "x"), lire(o, "y"), v.X, v.Y)
                end
            end
        end
        return l
    end)
    mini_notes[#mini_notes + 1] = tostring(ligne)
end

function mini_ecrire(nom)
    local f = io.open(nom, "w")
    f:write(table.concat(mini_notes, "\n") .. "\n")
    f:close()
end
