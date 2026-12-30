# Changelog

## v1.0.2 (2026-12-30)
- Fixed `[SSL: CERTIFICATE_VERIFY_FAILED] self-signed certificate in certificate chain` errors on TikTok and other CDNs
- Integrated `truststore` so Python uses the native Windows Certificate Store inside `KNIGHTDL.exe`
- Enabled `nocheckcertificate` in `yt-dlp` fetch/download options as a fallback against network/CDN SSL chain issues

## v1.0.1 (2026-12-28)
- Fixed `KNIGHTDL.exe` creating a stray `knightdl.log` text file in the same folder where it was launched
- In standalone `.exe` mode, logs (only written on error), `history.json`, and `settings.json` are now stored cleanly in `%LOCALAPPDATA%\KNIGHTDL\`
- In standalone `.exe` mode, downloads now default to `Downloads\KNIGHTDL\`

## v1.0.0 (2026-12-28)
- Initial stable release of **KNIGHTDL**
- Universal media info fetcher powered by `yt-dlp` (YouTube, TikTok, Instagram, X, SoundCloud, Vimeo, and 1,000+ sites)
- Video mode (MP4/MKV up to 4K) with automatic FFmpeg stream merging
- Audio-only mode (MP3 320/256/192/128 kbps) with embedded metadata & cover art
- High-speed downloading (12 concurrent fragment downloads + 10 MB HTTP chunks + auto retries)
- Real-time SSE progress bar (speed, ETA, file size) and multi-download concurrent queue
- Persistent download history with one-click Open File and Open Folder actions
- Standalone Windows desktop launcher (`launcher.py` + `scripts/KNIGHTDL_Silent.vbs` + custom icon shortcut installer)
- In-app `yt-dlp` updater and clean shutdown button
