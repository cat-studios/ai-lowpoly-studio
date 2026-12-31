# Meta App Review: what to record

Meta wants a **screen recording of the real app doing each thing** with a real Instagram account. You can't
submit until you've made at least one successful API call, so set up the token first (Settings → Posting → 📸 Instagram).

Before you record:
- Use a **second Instagram account** for the comments and add it to the app as an **Instagram Tester** (App Dashboard →
  App roles). Until the review passes, only people with a role can get DMs, so the recording works with that account.
- Record at 1080p or higher with captions or a voice-over in English. One video can cover every permission, but
  label each part. Win + Alt + R (Xbox Game Bar) records a window; OBS records the whole screen.
- Show the browser's address bar on the studio's pages, so the reviewer can see it's your app.

## The recording, part by part (about 3-4 minutes)

**1. Logging in / connecting (all permissions)**
- In the Meta App Dashboard: Instagram → API setup → Generate token → the Instagram login screen with the
  permissions listed → allow.
- Paste the token into Low Poly Studio → Settings → Posting → 📸 Instagram → 💾 Save → "✓ Connected as @yourname".
- Caption: "The account owner connects their own Instagram professional account to their own tool."

**2. `instagram_business_content_publish` - posting a Reel**
- Videos page → a video → 📤 Post → Instagram: ✏️ Caption & options → show the caption, the 🧪 Trial reel tick, the cover → 📸 Post now → confirm.
- The job log ending "posted as a trial reel" → open the Reel in Instagram (the 📸 chip on the card).
- Caption: "The owner publishes a Reel they made, from their own tool. Nothing is posted without them pressing Post."

**3. `instagram_business_manage_comments` - reading comments, replying**
- On the tester account (phone or another browser), comment the keyword under that Reel, e.g. "VOLCANO".
- Studio: Settings → Posting → 📸 Instagram → ▶ Check comments now → the status line counts it.
- Show the public reply "Sent! Check your DMs 📩" under the comment in Instagram.
- Caption: "The tool reads comments on the owner's own posts to find people who asked for the keyword gift."

**4. `instagram_business_manage_messages` - the private reply**
- Show the tester account's Instagram inbox: the DM from your account with the gift (your message or the video's little secret / facts / link).
- Caption: "One private reply per comment, only to people who commented the keyword, within 7 days."

**5. `instagram_business_manage_insights` - Stats (if you ask for it)**
- Stats → 🔄 Get the numbers → the Reel's views / reach next to the video.
- Caption: "The owner sees how their own posts did."

## Text for the review form (one per permission)

- **content_publish:** "Low Poly Studio is a private tool the account owner runs on their own PC to make short
  animated videos. The owner reviews each video and presses Post to publish it to their own Instagram account as a
  Reel or trial reel."
- **manage_comments:** "The tool reads comments on the owner's own Reels to find people who commented a keyword the
  video asked for, and posts a short public reply telling them to check their DMs."
- **manage_messages:** "Viewers who comment the keyword get one private reply (Instagram's comment private replies)
  with the free gift the video promised. Nobody else is messaged; one message per comment."
- **manage_insights:** "The owner sees the views and reach of their own posts next to each video, to learn what works."

Meta asks for the privacy policy URL on the app's Basic settings page before review: https://computingcat.com/lowpoly-studio/privacy.html.
