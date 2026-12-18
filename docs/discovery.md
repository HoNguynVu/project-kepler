# OptiBot mini-clone

## What the assistant should do

A customer wants to put a YouTube video on a screen. They need to know which app to open, where to paste the link, and how to display the saved video. A useful answer gives those steps and links to the exact Help Center article.

The [OptiBot product guide](https://support.optisigns.com/hc/en-us/articles/57688527779219-AI-Tools-in-OptiSigns-OptiBot-AI-Designer-OptiDev-and-the-AI-Connector) describes a portal assistant that can also inspect account information and perform actions. This project covers help questions answered from uploaded articles. Account access, device commands, and a custom chat interface are outside its scope.

## Response requirements

- Use only the uploaded Help Center articles. If the articles lack an answer, say what information is missing.
- Keep replies factual and concise. Use at most five bullets and link to the guide for longer procedures.
- Cite up to three relevant articles using their original `Article URL:` lines.

## Questions to try

These are expected answers based on the product guides. A live chat may phrase them differently.

| Question | What to check |
| --- | --- |
| How do I add a YouTube video? | Open **Files/Assets → Apps → YouTube**, paste the video URL, save the asset, then assign it to a screen or add it to a playlist. Cite the [YouTube guide](https://support.optisigns.com/hc/en-us/articles/360051014713-How-to-Use-YouTube-with-OptiSigns). |
| How do I play a whole YouTube playlist? | Choose the [YouTube Playlist app](https://support.optisigns.com/hc/en-us/articles/360059386254-How-to-Use-the-YouTube-Playlist-App-with-OptiSigns) and paste the playlist link. |
| Can I start the video at 1:30? | Use **Playback Options → Start At**. The [YouTube guide](https://support.optisigns.com/hc/en-us/articles/360051014713-How-to-Use-YouTube-with-OptiSigns) explains why a timestamp in the URL is removed. |
| How many screens are online in my account right now? | Explain that the uploaded articles contain no live account data. Avoid guessing a number. |

## Validation

During the trial, compare the original OptiBot's answer to the first question with the YouTube guide. Check which app it selects, what steps it gives, and where its links lead.

For the submission, repeat the first question in the configured assistant's Playground or AI Studio session. Capture the question, the answer, and its cited URL in `docs/screenshots/assistant-youtube.png`. Reference that image in the root README.
