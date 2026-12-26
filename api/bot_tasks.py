from bots.tasks import tool

about = "Jobs of Max's bots, when they ran and when they run next"
params = {}
reply = {"bots": [{"tool": "baranbot", "name": "DreamRimmer bot", "jobs": [{
    "job": "clean-up", "type": "scheduled", "status": "Waiting for scheduled time", "last": "2026-12-26T11:00:00Z", "next": "2026-12-26T12:00:00Z",
    "schedule": "0 * * * *", "updated": "2026-12-26T11:55:00Z",
}]}]}
run = tool.run
