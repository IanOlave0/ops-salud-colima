-- Convierte los enlaces relativos del repositorio en enlaces a GitHub,
-- para que funcionen dentro del PDF. Las rutas son relativas a docs/.
local REPO = "https://github.com/IanOlave0/ops-salud-colima/blob/main/"
function Link(el)
  local t = el.target
  if t:match("^%a+:") or t:match("^#") then return el end
  if t:match("^%.%./") then
    el.target = REPO .. t:gsub("^%.%./", "")
  else
    el.target = REPO .. "docs/" .. t
  end
  return el
end
