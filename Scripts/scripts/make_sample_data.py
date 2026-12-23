import csv
import json
import random
from pathlib import Path

random.seed(42)

ROOT = Path("data")
KB, EVAL, MOCK = ROOT / "kb", ROOT / "eval", ROOT / "mock"
for p in (KB, EVAL, MOCK):
    p.mkdir(parents=True, exist_ok=True)

ARTICLES = {
"account_password_reset.md": """# Password reset

## Symptoms
User cannot log in, or says the password expired or was forgotten.

## Category
Account access

## Resolution steps
1. Confirm the user's identity through the approved verification method.
2. Open the identity portal and choose "Reset password".
3. Send a temporary password to the registered recovery email.
4. Ask the user to sign in and set a new password immediately.
5. Confirm the user can reach email and company apps.

## Escalate if
- The account is locked for a security reason.
- The user cannot be verified.
- The reset fails more than twice.
""",
"network_vpn_failure.md": """# VPN connection failed

## Symptoms
VPN client shows "connection failed", stays on "connecting", or drops after a short time.

## Category
Network

## Resolution steps
1. Confirm the user has a working internet connection without the VPN.
2. Ask the user to fully close and reopen the VPN client.
3. Check that the client is the latest approved version and update it if not.
4. Ask the user to switch networks (for example, from home Wi-Fi to a mobile hotspot).
5. Reboot the laptop and try again.

## Escalate if
- Several users report the same failure at once.
- The error mentions certificates or authentication after a password reset.
- The user needs access to a new restricted resource.
""",
"email_not_syncing.md": """# Email not syncing

## Symptoms
New mail is missing, the inbox is stuck on updating, sent mail is stuck in the outbox, or the mailbox is full.

## Category
Email and calendar

## Resolution steps
1. Check the user's internet connection.
2. Confirm the mail app is not in offline mode.
3. Check mailbox storage and ask the user to archive or delete large items if it is full.
4. Restart the mail app, then restart the device if the issue remains.
5. Remove and re-add the mail account if syncing still fails.

## Escalate if
- Emails have disappeared or the mailbox was deleted.
- The user reports a suspicious message or clicked a suspicious link.
- Syncing fails for many users.
""",
"printer_offline.md": """# Printer offline or not printing

## Symptoms
Printer shows offline, print jobs are stuck in the queue, or pages print blank.

## Category
Hardware and printers

## Resolution steps
1. Confirm the printer is powered on and connected to the network.
2. Ask the user to cancel stuck jobs from the print queue.
3. Restart the print spooler service or the user's print app.
4. Remove and re-add the printer on the user's laptop.
5. Print a test page.

## Escalate if
- The printer makes unusual noises or smells like burning.
- There is a paper jam the user cannot reach.
- The printer is offline for every user.
""",
"software_install_request.md": """# Software install or license problem

## Symptoms
User needs an application installed, sees "admin rights required", gets a license error, or an app crashes on launch.

## Category
Software

## Resolution steps
1. Check whether the application is on the approved software list.
2. If approved, push the install from the company software portal or guide the user to it.
3. For license errors, confirm the user has an assigned license and re-sign in.
4. For crashes after an update, ask the user to repair or reinstall the app.
5. Confirm the app opens correctly.

## Escalate if
- The software is not on the approved list and needs a purchase decision.
- The antivirus flags the file as malicious.
- The license pool is empty.
""",
"laptop_running_slow.md": """# Laptop running slow

## Symptoms
Slow startup, freezing apps, high fan noise, or very little free disk space.

## Category
Performance

## Resolution steps
1. Ask how long the problem has lasted and whether anything changed recently.
2. Open the task manager and check which apps use the most memory or CPU.
3. Close unneeded apps and browser tabs.
4. Check free disk space and remove large unused files.
5. Install pending system updates and restart.

## Escalate if
- The laptop overheats or shuts down by itself.
- The device is out of warranty and crashes repeatedly.
- Performance does not improve after the steps above.
"""
}

for name, text in ARTICLES.items():
    (KB / name).write_text(text, encoding="utf-8")

# category: (article, resolvable tickets, escalation tickets)
TICKETS = {
"Account access": ("account_password_reset.md",
  ["hi i cant log in, think my password expired",
   "forgot my password need to reset it",
   "it says my password is incorrect, i changed it last week",
   "how do i reset my login password",
   "cant sign in to my laptop after the holiday",
   "password reset link isnt coming to my email"],
  ["my account got locked after 5 wrong tries and security flagged it",
   "someone logged into my account and i didnt do it"]),
"Network": ("network_vpn_failure.md",
  ["vpn keeps saying connection failed",
   "cant connect to vpn from home",
   "vpn connects then drops after a minute",
   "vpn client stuck on connecting",
   "not able to reach internal sites, vpn not working",
   "vpn gives authentication failed error"],
  ["vpn seems down for everyone in our team",
   "need vpn access to a new restricted server"]),
"Email and calendar": ("email_not_syncing.md",
  ["outlook not syncing new mails since morning",
   "my emails are not coming in on my phone",
   "mailbox full cant receive mails",
   "calendar invites are missing",
   "outlook stuck on updating inbox",
   "sent mails stuck in outbox"],
  ["got a suspicious email asking for my login and i clicked the link",
   "all my old emails disappeared"]),
"Hardware and printers": ("printer_offline.md",
  ["printer on 3rd floor says offline",
   "cant print anything its stuck in queue",
   "printer showing offline since morning",
   "print job stuck and wont delete",
   "document prints but pages come out blank",
   "wont print from my laptop only"],
  ["printer is making a grinding noise and smells burnt",
   "paper jam deep inside and i cant reach it"]),
"Software": ("software_install_request.md",
  ["need to install zoom on my laptop",
   "please install vs code for me",
   "how do i request new software",
   "app install says admin rights required",
   "app crashes on launch after the update",
   "license expired error when i open the app"],
  ["need paid design software purchased for my team",
   "antivirus flagged the app as malware after install"]),
"Performance": ("laptop_running_slow.md",
  ["laptop very slow since last week",
   "my pc takes 10 minutes to boot",
   "disk almost full cant save files",
   "laptop fan is loud and system lagging",
   "chrome uses too much memory",
   "apps freeze every few minutes"],
  ["laptop overheats and shuts down by itself",
   "laptop is 5 years old and keeps crashing"]),
}

rows = []
for category, (article, resolve, escalate) in TICKETS.items():
    for text in resolve:
        rows.append([text, category, "resolve", "search_kb", article])
    for text in escalate:
        rows.append([text, category, "escalate", "escalate_ticket", "none"])

random.shuffle(rows)
rows = [[f"T{i:03d}"] + r for i, r in enumerate(rows, start=1)]

with open(EVAL / "tickets.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["ticket_id", "ticket_text", "category",
                "expected_action", "expected_tool", "expected_article"])
    w.writerows(rows)

holdout = sorted(random.sample([r[0] for r in rows], 10))
(EVAL / "holdout_ids.txt").write_text("\n".join(holdout), encoding="utf-8")

mock = {
    "T001": {"status": "open", "assignee": "service-desk"},
    "T002": {"status": "in_progress", "assignee": "network-team"},
    "T003": {"status": "resolved", "assignee": "service-desk"},
    "T004": {"status": "waiting_on_user", "assignee": "service-desk"},
    "T005": {"status": "escalated", "assignee": "security-team"},
}
(MOCK / "ticket_status.json").write_text(json.dumps(mock, indent=2), encoding="utf-8")

print(f"Articles: {len(ARTICLES)} | Tickets: {len(rows)} | Holdout: {len(holdout)}")