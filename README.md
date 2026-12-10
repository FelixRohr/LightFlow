# LightFlow

Browserbasierte Lichtsteuerung für Linux (Debian / Ubuntu / Linux Mint): LedFx-Einfachheit, QLC+-Szenen, Madrix-artiges Pixel-Mapping, Audio-Sync und 3D-Visualisierung. DMX-, Art-Net- und Universe-Details bleiben vor dem Bediener verborgen.

## Architektur

```
Audio (ALSA/Pulse/PipeWire) → Analyse (FFT, Bänder, Kick/Snare/Beat, BPM)
                                   ↓
Szene → Effect Engine (Motion + Color + Audio + Overlay) → Virtual Pixel Space
                                   ↓ (nur hier: Universe/Kanal/Protokoll)
              Output-Plugins: Art-Net · DDP · WLED Sync · sACN
```

* **Backend** (`backend/`): Python 3.12, FastAPI, asyncio, REST + WebSocket (`/ws`, Frames + Audio mit 30 Hz, Engine 60 FPS).
* **Frontend** (`frontend/`): React + TypeScript + Tailwind + Three.js, Single Page App, touch-optimiert, responsiv.
* **Virtual Pixel Space**: jede physische LED bekommt einen globalen virtuellen Pixelindex. Effekte kennen ausschließlich virtuelle Pixel. Pfade verketten Segmente über Controller-, Universe- und Protokollgrenzen hinweg.

### Bedienung

| Tab | Funktion |
|---|---|
| Live | 7 Quick-Presets (Warmup, Lounge, Party, Peak Time, Festival, Strobe, Black), Master/Helligkeit/Speed, Blackout, Audio-Meter, Effekt-Komposition, Ziele (Segment/Gruppe/Pfad/Gesamt), Szenen speichern |
| 2D Mapper | Drag & Drop, Rotation (Handle), Skalierung, Formen linear/Rechteck/freier Pfad, Gruppen, alle Segment-Properties |
| Konsole | Party-Konsole: Pads nach Kategorie (Quick, Sound, Ambient, Party, Eigene). Antippen zeigt eine Live-Vorschau im 3D-Viewer, **GO** startet auf dem Ausgang (oder „Sofort starten“). Zweiter Viewer zeigt den echten Ausgang. Playlist-Steuerung, Blackout, Master |
| Playlists | Szenen-Playlists mit Dauer in Sekunden oder Beats, Reihenfolge, Wiederholen, Zufall |
| 3D | Three.js-Editor: Segment anklicken, per Gizmo verschieben/drehen (Raster optional) oder numerisch eingeben. Buttons: Flach, An der Decke, Aufrecht, Hängend. Live-Farben synchron zur Ausgabe |
| Pfade & Gruppen | Virtuelle Animationsrouten, logische Gruppen |
| Setup | Audio-Eingang und Netzwerk-Interface (immer manuell), Geräte mit Discovery und manueller Eingabe |

**3D-Koordinaten:** X/Y = Boden, Z = Höhe (Meter). Segmente haben Drehung (um Z), Neigung `rotation_y` (−90° aufrecht, +90° senkrecht hängend) und Roll `rotation_x`. Effekte wie *Raum-Sweep* und *Rain* nutzen die echte Höhe, *Kick Ripple* breitet sich im Raum aus.

**Effekte:** ca. 40 Presets, u. a. soundreaktive wandernde Effekte: Sound Flow (Musik wandert durch den Pfad), Beat Runner, Equalizer, VU Meter, Kick Ripple, Meteors, Color Wipe, Raum-Sweep, Rain.

**Keine Automatik:** Audio-Gerät und Netzwerk-Interface werden nie automatisch gewählt oder gewechselt. Ohne Auswahl sendet LightFlow nicht und analysiert kein Audio. Zum Testen gibt es das manuell wählbare „Demo signal“ (synthetischer 124-BPM-Loop).

### Ausgabe-Protokolle

Intern hat jedes (Gerät, Protokoll) einen linearen Kanalpuffer: Kanal = `Universe·512 + Startkanal − 1`.

* **Art-Net**: ArtDMX Unicast, Port 6454, Universe wie konfiguriert.
* **sACN (E1.31)**: Unicast Port 5568, LightFlow-Universe 0 = sACN-Universe 1.
* **DDP**: Port 4048, Offset aus dem linearen Puffer (Universe wird zum Offset).
* **WLED Sync**: WLED UDP Realtime (DNRGB), Port 21324.

Alle Ausgaben sind Plugins (`@register_output`). Eigene Plugins (z. B. MIDI/OSC/MQTT) können als `*.py` in `<datenverzeichnis>/plugins/` abgelegt werden. Alle Sockets binden an das gewählte Interface.

### Discovery (Hintergrund)

WLED (mDNS + `/json/info`), Art-Net (ArtPoll), DDP (Query), sACN (Source-Discovery-Universe 64214; sACN-Empfänger melden sich protokollbedingt nicht – WLED-Geräte werden per mDNS gefunden). Läuft nur auf dem gewählten Interface; Hinzufügen und manuelle Eingabe sind immer Benutzeraktion.

## Installation (Debian / Ubuntu / Mint)

```bash
sudo ./deploy/install.sh        # systemd-Dienst auf Port 8080
```

Manuell / Entwicklung:

```bash
sudo apt install python3-venv libportaudio2 nodejs npm iputils-ping
python3 -m venv .venv && . .venv/bin/activate
pip install -e "backend[dev]"
cd frontend && npm install && npm run build && cd ..   # baut nach backend/lightflow/static
lightflow --host 0.0.0.0 --port 8080                   # Daten: ~/.local/share/lightflow
```

Frontend-Entwicklung: `lightflow --port 8080` und `npm run dev` in `frontend/` (Proxy auf 8080).
Tests: `cd backend && pytest`.

> LightFlow hat keine Authentifizierung. Standard-Bind ist `127.0.0.1`; nur in vertrauenswürdigen Netzen mit `--host 0.0.0.0` betreiben.

## REST-API (Auszug)

`GET /api/state`, `/api/effects`, `/api/geometry`, `/api/audio/devices`, `POST /api/audio/select`, `/api/network/interfaces`, `POST /api/network/select`, `/api/discovery`, CRUD für `/api/{devices,segments,groups,paths,scenes}`, `POST /api/scenes/{id}/activate`, `POST /api/live`, `PUT /api/live/scene`, `POST /api/scenes/{id}/preview`, `DELETE /api/preview`, CRUD `/api/playlists`, `POST /api/playlists/{id}/play`, `/api/playlists/{stop,next,prev}`.
