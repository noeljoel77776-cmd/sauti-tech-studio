# Sauti Studio 2.0

An automatic content studio. It finds trending topics, has AI agents research them and write natural **Swahili**
carousels and animated videos with a **local Swahili voice-over**, posts them to **Instagram + TikTok** on a schedule,
and grows the account with **comment → DM** automation, tracked links, a link-in-bio page and WhatsApp lead capture.
It supports multiple brands.

- **Open:** *Sauti Studio* in Applications / Launchpad (or http://localhost:8800)
- **Brain:** Claude Code on this Mac, using your Claude login. **No API key.**
- **Talk to it:** in Claude Code say e.g. "tengeneza post kuhusu …". The `sauti-tech` agent drives everything.
- **Runs 24/7:** a background service (`com.sautistudio.server`) keeps the autopilot going, even with the window closed.

## Agents
| Agent | Does |
|---|---|
| Trend Scout | Hacker News, Reddit, The Verge, TechCrunch, Ars, TechCabal, Google Trends TZ, Google News for the brand niche + your RSS feeds; ranks topics for your audience |
| Researcher | Web research with sources |
| Swahili Writer | Bongo-style Swahili slides, video script, caption, hashtags, keyword, DM; fact-check gate |
| Designer | Carousels in 3 styles (Bold, Clean, News) with your colours and logo |
| Voice | Local Swahili TTS (Meta MMS) |
| Animator | 9:16 videos in 2 styles (Kinetic, News studio), synced subtitles, optional `assets/music.mp3` |
| Publisher | Instagram carousel + Reel, TikTok video. Two ways to connect: **Log in** (browser) or **Official connect** (OAuth) |
| Growth | Comment keyword → DM + public reply (official Instagram connect only), follower tracking, learns best hours |
| Money | Offers/affiliate links matched into DMs, click tracking, link-in-bio, WhatsApp leads + CSV export |

## Quality pipeline (every post)
1. **Greenlight** scores the topic (trend, audience fit, freshness, hook potential, risk) - weak trend topics are skipped.
2. **Researcher** + **Writer** (playbook-driven, human-sounding script; lines hard-limited to ~2-3 s).
3. **Hook agent** writes 7 hooks and keeps the strongest; **script check** must pass before anything is rendered.
4. **Visual Hunter**: photos (Wikimedia/Openverse, + Pexels with a free key), 3D icons + real logos (Iconify), B-roll video clips (Pexels key recommended).
5. **Motion engine** (app/motion: HTML/CSS + GSAP filmed in Chrome, 1080x1920/30fps): Clean / Kinetic / News styles, curated palettes, word-synced captions, sound design.
6. **Voice**: Chatterbox (human-like, Swahili + English + more, voice cloning) with automatic re-recording of unclear lines; Kokoro/MMS fallbacks.
7. **Video QA agent** watches + listens, compares with your saved references, fixes and re-renders; **Creative Director** gives the final score.

## Connecting accounts (Brand & Accounts page)
- **Log in** opens Chrome. Log in once and the studio posts through the website. Nothing to register.
  Used only for **posting**: automated DMs through the website get accounts blocked, so they aren't offered.
- **Official connect** uses Instagram's or TikTok's own approval screen and enables automatic DMs.
  The owner registers one Meta app and one TikTok app, then puts the keys in Settings along with a Public URL (e.g. free ngrok static domain).
  Meta needs App Review before DMs reach the public; TikTok posts are private until TikTok audits the app.

## Commands
`.venv/bin/python sauti.py status|scout|topics|make <id>|make-custom "title"|content|show <id>|approve <id>|revise <id> "notes"|publish <id>|dms|brands|pause|resume [--brand N]`

Install/update the Mac app + service: `packaging/install_app.sh` · remove: `packaging/uninstall_app.sh`
Logs: `data/server.log` · data: `data/sautitech.db` · media: `data/media/` · browser sessions: `data/browser/`

## Notes
- The MMS-TTS voice is licensed **non-commercial (CC-BY-NC-4.0)**. Swap in a commercially licensed Swahili voice in `app/agents/voice.py` before selling.
- Browser posting depends on the Instagram/TikTok web UI. If they change it, a step can fail; a screenshot is saved in `data/browser/last_error_*.png`.
