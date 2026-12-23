# Channel publisher

Use Python 3.11 or newer. Run these commands from the repository root.

```sh
python -m unittest discover -s bot
python bot/update.py
```

By default the publisher reads `channels.json`, validates the whole file and updates
`public/data/channels.json` atomically. It skips identical output. A failed check or
download exits with code 1 and leaves the previous file in place. Local builds and
tests run offline. With `VIVO_OFFICIAL=1`, the live TV updater fetches public playlist text only. It reads three selected entries from IPTV-org, checks each hostname and path, and checks the master plus one same-host variant for browser access, an active playlist and absence of encryption tags. It makes no request for keys or video segments. A passing candidate replaces the configured address in generated output only. A failed check retains the configured fallback, which may itself be offline. Playback can vary by country. A manual provider override outside the listed URL family takes priority. The M3U output excludes the Player tests group.

With `VIVO_OFFICIAL=1` the optional official-source module checks the public talkSPORT and FIBA 3x3 video feeds and requests YouTube embed metadata. That option is on in the Pages workflow unless a provider catalog is configured.

## Input

```json
{
  "channels": [
    {
      "id": "123",
      "name": "Example match",
      "group": "Football",
      "starts": "2030-05-01T18:00:00Z",
      "ends": "2030-05-01T20:00:00Z",
      "sources": [
        {"label": "Main", "type": "dash", "url": "https://media.example.com/match.mpd"}
      ]
    }
  ]
}
```

Replace the example URL with a public source you have permission to distribute.
Use a unique string of 1–32 digits for each ID. Both lists must contain at least
one item. Use plain text for names, groups and source labels. Unknown fields
and repeated JSON keys are rejected. The input limit is 1 MiB.

- `dash` and `hls` use public HTTPS manifest URLs.
- `youtube` requires `https://www.youtube-nocookie.com/embed/VIDEO_ID` with an 11-character ID.
- Omit either UTC boundary to leave that side open. Omit both for a continuous channel.
  The output adds `status` to each channel. It sets `sources` to an empty list when
  `upcoming` or `ended`. A channel becomes `live` at its start and ends at its end time.
  Rebuild periodically to refresh the snapshot. Status reflects the schedule alone.

## Optional provider feed

To replace the local input, set both environment variables on the publishing machine.
Leave both unset for local builds.

| Variable | Example |
| --- | --- |
| `VIVO_CATALOG_HOST` | `catalog.example.com` |
| `VIVO_CATALOG_URL` | `https://catalog.example.com/channels.json` |

The feed must use the same JSON format. Configure the exact approved hostname
separately from the URL. The publisher checks DNS addresses, verifies HTTPS on port
443 and requires HTTP 200 without redirects. Keep the feed URL in a secret if it
contains a private query. The publisher never writes the feed URL to the directory.

## Public data

Assume viewers can read every published field and any files in a public repository,
including history. Keep keys, customer credentials and private playback URLs out of
the input. The publisher rejects IP literals, local hostname suffixes, URL credentials,
explicit ports, queries and fragments on media sources. It checks media hostnames
offline, so verify that each domain is trusted and that paths contain no secrets.
Time windows control the displayed list only. Use a provider's authenticated playback
service when viewers need individual access checks.
