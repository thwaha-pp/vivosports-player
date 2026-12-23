# VivoSports Player

[Open the channel directory](https://thwaha-pp.github.io/vivosports-player/) · [Player test](https://thwaha-pp.github.io/vivosports-player/player.html?id=123) · [Bot runs](https://github.com/thwaha-pp/vivosports-player/actions/workflows/publish.yml)

## Make a Blogger link

1. Pick a channel in the directory. Check the preview.
2. Press **Copy** beside **Blogger page**. Use that full link in your watch button.
3. To place a video directly inside a different post, press **Copy iframe** and paste the HTML into that post's HTML editor.

The player reads the number after `?id=`. Your existing Blogger wrapper reads the URL after `?vivo=`. The directory puts the complete player URL into that field and escapes it once. Neither a bare number nor iframe markup goes after `vivo=`.

| ID | Selection | Player |
|---|---|---|
| [10](https://thwaha-pp.github.io/vivosports-player/player.html?id=10) | talkSPORT sports discussion | Official YouTube embed |
| 101 and 102 | 49er Sailing and FIBA 3x3 archived events | Official YouTube embeds |
| 201 and 202 | Latest eligible talkSPORT and FIBA 3x3 uploads when available | Official YouTube embeds |
| 123 | Angel One test clip with DASH and HLS choices | Shaka |
| 145 | Angel One HLS test clip | Shaka |
| 146 | DASH-IF live simulator | Shaka |

Availability varies by publisher, territory and time. The publishers can end live broadcasts or change embed settings. Their official players stay intact. The sports samples do not include a paid-channel package. A new upload may be a highlight, interview or short. Only the live simulator is a synthetic real-time test feed.

## Direct IPTV playlist

[Download vivosports.m3u](https://thwaha-pp.github.io/vivosports-player/vivosports.m3u) or open its URL in an IPTV application with DASH and HLS support. The playlist contains only direct, public media entries available in the current schedule. Duplicate URLs appear once. Official YouTube videos stay in their own player. The bundled settings provide three test sources and no paid or broadcast TV channels. Add authorized public manifests to the catalog to include them in the next playlist. Always use the player page URL, not the M3U URL, in the Blogger wrapper.

## Change a feed and keep the same link

Open [channels.json](https://github.com/thwaha-pp/vivosports-player/edit/main/channels.json) in GitHub. Keep the same ID and edit its name and public sources. To add a channel, copy a whole channel entry, separate entries with a comma and give it an unused numeric ID in quotes. Commit to main. The Actions page shows whether the new version was accepted. Keep all provider secrets and private URLs out of this public repository.

The [publisher guide](bot/README.md) shows the fields and UTC start and end times. A channel becomes visible for playback only within its window. The player checks again each minute and stops at the published end time. An event can start late if a scheduled build is delayed. These windows control the directory and cannot revoke a URL someone has already copied.

## How the bot works

GitHub Actions runs on main-branch updates, manual runs and a twice-hourly schedule at minutes 15 and 45 UTC. Scheduled runs may start late or be skipped by GitHub. For a time-sensitive change, open [Publish VivoSports](https://github.com/thwaha-pp/vivosports-player/actions/workflows/publish.yml), select **Run workflow**, leave the branch on **main**, and confirm **Run workflow**. The directory's Refresh button reads the last published data. It does not start the bot. The workflow tests code, validates the catalog, builds a static snapshot and deploys only the `public` folder. It skips unchanged scheduled deployments. A failed validation leaves the last successful deployment in place. Generated data lives on [Pages](https://thwaha-pp.github.io/vivosports-player/data/channels.json). No bot commit or personal GitHub token is required.

The optional sports updater reads the official [talkSPORT](https://www.youtube.com/channel/UCWw6scNyopJ0yjMu1SyOEyw) and [FIBA 3x3](https://www.youtube.com/channel/UC7LpyJP5fupiJu2CdzRQheg) public feeds. It checks issuer IDs and YouTube embed metadata for recent uploads. A missing publisher response can temporarily omit the corresponding optional slot. A manual entry for 201 or 202 wins. The bot does not discover replacement paid channels, bypass restrictions or renew protected sessions. If the 24/7 broadcaster changes its video ID, update entry 10 in channels.json after checking the new official embed. The [49er archive](https://49er.org/biting-the-bullets/) and [FIBA 3x3 replay](https://www.youtube.com/watch?v=eVYrNZr0C10) use their original publishers’ video players.

For an authorized upstream catalog with the [same schema](bot/README.md), set the Actions variable `VIVO_CATALOG_HOST` and the Actions secret `VIVO_CATALOG_URL`. That catalog replaces the bundled list and optional YouTube additions. Only send public media addresses for distribution. Use a separate authenticated provider backend for protected playback.

## Work locally

Use Python 3.11 or later from this folder. Run the following commands in order.

```sh
python -B bot/update.py
python -m http.server 4173 --bind 127.0.0.1 --directory public
```

Open [the local directory](http://127.0.0.1:4173/). Use local preview for development only. Blogger requires a public HTTPS player URL. To include recent official videos, set `VIVO_OFFICIAL=1` in your environment before running the updater. Test with `python -B -m unittest discover -s bot` and `node --test tests/links.mjs` using Node 20 or later.

## Media and infrastructure

[Shaka Player](https://github.com/shaka-project/shaka-player) loads [Shaka demonstration assets](https://github.com/shaka-project/shaka-player/blob/main/demo/common/assets.js) or the [DASH-IF live simulator](https://livesim2.dashif.org/) for testing. The viewer connects to those providers or to [YouTube's official embedded player](https://developers.google.com/youtube/player_parameters). The hosting site does not redistribute video segments. Check [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) before commercial use. Use your own hosting and licensed distribution for a commercial service.
