"""
Lightweight learning-loop report (free, optional).
Reads your own uploaded videos' public stats via the free YouTube Data API
videos.list endpoint (same auth path the upload already uses). Writes a small
reports/retention.md the bot commits back so you can spot which titles/hooks
are performing. NEVER raises -- if anything fails, it just skips.
"""
import json
import os
import subprocess
from datetime import datetime, timezone, timedelta

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def _get_credentials():
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=SCOPES,
    )
    creds.refresh(Request())
    return creds


def main():
    try:
        import config
        os.makedirs("reports", exist_ok=True)
        youtube = build("youtube", "v3", credentials=_get_credentials())
        # find the channel id
        try:
            ch = youtube.channels().list(part="snippet", mine=True).execute()
        except Exception:
            # Token only has youtube.upload scope -- the analytics report can't
            # enumerate the channel. Skip cleanly: this report is optional and
            # must never look like a failure.
            print("[report] optional: token lacks youtube.readonly scope -- skipping cleanly")
            return
        if not ch.get("items"):
            print("[report] no channel found -- skipping")
            return
        channel_id = ch["items"][0]["id"]

        # grab the most recent 15 uploads
        pl = youtube.playlistItems().list(
            part="contentDetails", playlistId="UU" + channel_id[2:], maxResults=15
        ).execute()
        ids = [i["contentDetails"]["videoId"] for i in pl.get("items", [])]
        if not ids:
            print("[report] no videos yet -- skipping")
            return

        stats = youtube.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids)).execute()
        rows = []
        now = datetime.now(timezone.utc)
        for v in stats.get("items", []):
            title = v["snippet"]["title"][:60]
            published = v["snippet"]["publishedAt"]
            views = int(v["statistics"].get("viewCount", 0))
            likes = int(v["statistics"].get("likeCount", 0))
            comments = int(v["statistics"].get("commentCount", 0))
            duration = v["contentDetails"].get("duration", "")
            rows.append({"title": title, "published": published, "views": views, "likes": likes, "comments": comments, "duration": duration})

        rows.sort(key=lambda r: r["views"], reverse=True)
        lines = ["# Retention & Views Report", "", f"Generated: {now.isoformat(timespec='minutes')}", "", "| Title | Views | Likes | Comments | Published |", "|---|---|---|---|---|"]
        for r in rows[:10]:
            lines.append(f"| {r['title']} | {r['views']} | {r['likes']} | {r['comments']} | {r['published'][:10]} |")
        lines.append("")
        lines.append("> See which titles/hooks pull views. Views rank is a rough signal; ")
        lines.append("> the Shorts feed cares most about 'viewed vs swiped away' and '% viewed' in Studio.")
        with open("reports/retention.md", "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print(f"[report] wrote reports/retention.md with {len(rows)} videos")
    except Exception as e:
        print(f"[report] skipped (optional, no failure): {e}")


if __name__ == "__main__":
    main()
