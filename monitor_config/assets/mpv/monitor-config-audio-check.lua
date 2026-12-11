-- monitor-config-audio-check.lua
-- A monitor-config (Kijelző beállítások) telepíti: Beállítások → Hang.
-- Kézzel ne szerkeszd: a beállítás ki-/bekapcsolása felülírja vagy törli.
--
-- Ha az mpv nem tudja megnyitni a hangkimenetet (jellemzően mert az
-- EasyEffects vagy a FluidSynth foglalja a HDMI-t, "Device or resource
-- busy"), a képernyőn kiírja, hogy nincs hang és ki foglalja a kimenetet
-- (`monitor-config --check-audio`).

local OSD_SECONDS = 8
local warned_at = -100

local function show(text)
    mp.osd_message("⚠ Nincs hang: " .. text, OSD_SECONDS)
    mp.msg.warn("Nincs hang: " .. text)
end

local function warn()
    local now = mp.get_time()
    if now - warned_at < 15 then
        return
    end
    warned_at = now
    mp.command_native_async({
        name = "subprocess",
        args = { "monitor-config", "--check-audio" },
        capture_stdout = true,
        playback_only = false,
    }, function(success, res)
        local first = success and res and res.stdout and res.stdout:match("^[^\n]+")
        if success and res.status == 2 and first then
            show(first .. "\n(Kijelző beállítások → Hibaelhárítás → Bezárás)")
        else
            show("a hangkimenet nem nyitható meg (foglalt lehet, pl. EasyEffects).")
        end
    end)
end

-- 1) Az mpv saját hibaüzenete a hangkimenet megnyitásakor.
mp.enable_messages("warn")
mp.register_event("log-message", function(e)
    local text = (e.text or ""):lower()
    if (e.prefix == "ao" or e.prefix == "ao/alsa" or e.prefix == "cplayer")
        and (text:find("resource busy", 1, true)
             or text:find("could not open/initialize audio device", 1, true)) then
        warn()
    end
end)

-- 2) Tartalék: fájl betöltése után van hangsáv, de nincs élő hangkimenet.
mp.register_event("file-loaded", function()
    mp.add_timeout(2, function()
        local aid = mp.get_property("aid")
        if aid and aid ~= "no" and not mp.get_property("current-ao") then
            warn()
        end
    end)
end)
