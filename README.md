# 🔐 Cisco ESA Lab — SMTP Tester

> A complete lab environment to test and practice \\\\\\\\\\\\\\\*\\\\\\\\\\\\\\\*Cisco Email Security Appliance (ESA)\\\\\\\\\\\\\\\*\\\\\\\\\\\\\\\* defenses.
> Built for \\\\\\\\\\\\\\\*\\\\\\\\\\\\\\\*CCNP Security SCOR 350-701\\\\\\\\\\\\\\\*\\\\\\\\\\\\\\\* study.

\---

## 📌 Lab Topology

`
OUTSIDE (VMnet8)          INSIDE (VMnet1)
192.168.144.0/24          192.168.81.0/24
──────────────────────────────────────────────────────────
┌───────────────┐                     ┌──────────────┐
│  **Kali eth0**    │                     │   **Cisco ESA**  │
│ sender side   │                     │ 192.168.81.99│
│192.168.244.142│                     └──────┬───────┘
└──────┬────────┘                            │
│                                     │ delivers
▼ SMTP                                ▼

&#x20;  
┌──────────────┐    inside .81.100     ┌───────────────┐
│     **ASA**      │ ◄───────────────────  │  Kali eth1    │
│out .244.200  │  crosses Firewall     │ **MailHog Inbox** │
│in  .81.100   │ ───────────────────►  │192.168.81.206 │
└──────────────┘                       └───────────────┘



### &#x20;          **VMWARE**

──────────────────────────────────────────────────────────

```

Kali uses \\\\\\\*\\\\\\\*two NICs\\\\\\\*\\\\\\\* — one on the outside (sender) and one on the inside (MailHog inbox).

\\\\\\\\---

## 📁 Project Structure

```

A Cisco ESA Email Security Lab with ASA, PNetLab \& a Custom SMTP Tester/
├── server.py              ← Python Flask backend (real SMTP)
├── index.html             ← Frontend UI (email composer)
├── requirements.txt       ← Python dependencies
├── README.md              ← This file
└── Cisco\_ESA\_Guide.pdf    ← ESA full study guide

```

\\\\\\\\---

## ⚙️ Installation

```bash
cd esa-lab-smtp-tester
pip install -r requirements.txt --break-system-packages
python3 server.py
```

Then open `index.html` in your browser.

\---

## 🌐 PHASE 0 — Kali Dual-NIC Setup

In VMware add a second network adapter to Kali:

```
Adapter 1 → VMnet8   (outside / sender)
Adapter 2 → VMnet1   (inside / MailHog inbox)
```

Assign IPs on Kali:

```bash
ip addr show                          # find interface names

ip addr add 192.168.244.142/24 dev eth0   # sender (outside)
ip addr add 192.168.81.206/24  dev eth1   # MailHog (inside)
```

\---

## 🔍 PHASE 1 — Network Verification

```bash
ping 192.168.244.99     # ASA outside
ping 192.168.81.99     # ESA (through ASA)
```

✅ Both must reply before continuing.

\---

## 📧 PHASE 2 — ESA Configuration

### Login to ESA GUI

```
Browser:  https://192.168.81.99
Username: admin
Password: ironport
```

### Configure Listener

```
GUI → Network → Listeners → Add Listener

Name:      InboundMail
Interface: Data 1 (192.168.81.99)
Port:      25
Type:      Public
```

### Configure RAT

```
GUI → Network → Listeners → InboundMail
→ Recipient Access Table → Add entry:

Address: esa.local.com   Action: Accept
Address: ALL             Action: Reject
```

### Configure HAT

```
GUI → Network → Listeners → InboundMail

Add sender group: BLACKLIST  → Policy: REJECT
Add sender group: WHITELIST  → Policy: TRUSTED
```

### Configure SMTP Route (deliver clean mail to MailHog)

```
GUI → Network → SMTP Routes → Add route:

Domain:      esa.local.com
Destination: 192.168.81.206   (Kali inside / MailHog)
Port:        25
```

\-------------------------------------------------------------------------------------------------------------------------------------------

**The ESA receives Kali's connection but has no route to send the reply back, so the TCP handshake never completes and the port reads CLOSED.**

**Set the ESA's default gateway to the ASA inside interface.**

**On the ESA CLI:**

**> setgateway**

**Enter 192.168.81.100 (the ASA inside interface) as the default gateway, then commit:**

\-------------------------------------------------------------------------------------------------------------------------------------------

## 📬 PHASE 3 — MailHog on Kali (email inbox)

```bash
apt install golang -y
go install github.com/mailhog/MailHog@latest

# bind SMTP to port 25 so the whole lab uses one port
sudo \\\\\\\~/go/bin/MailHog -smtp-bind-addr 0.0.0.0:25 \\\\\\\&
```

🌐 Open inbox: `http://127.0.0.1:8025`

> Note: MailHog defaults to SMTP port \\\\\\\\\\\\\\\*\\\\\\\\\\\\\\\*1025\\\\\\\\\\\\\\\*\\\\\\\\\\\\\\\*. The flag above forces port \\\\\\\\\\\\\\\*\\\\\\\\\\\\\\\*25\\\\\\\\\\\\\\\*\\\\\\\\\\\\\\\* to match the rest of the lab.

\---

## 🛡️ PHASE 4 — ASA Configuration

```
! ===== INTERFACES =====
interface GigabitEthernet0/0
 nameif outside
 security-level 0
 ip address 192.168.244.225 255.255.255.0
 no shutdown

interface GigabitEthernet0/1
 nameif inside
 security-level 100
 ip address 192.168.81.100 255.255.255.0
 no shutdown

! ===== STATIC NAT — inbound mail to ESA =====
! Outside hits 192.168.244.99:25 → translated to ESA 192.168.81.99:25
object network ESA\\\\\\\\\\\\\\\_SERVER
 host 192.168.81.99
 nat (inside,outside) static 192.168.244.99 service tcp smtp smtp

! ===== PAT — inside reaching internet (Talos, DNS, updates) =====
object network INSIDE\\\\\\\\\\\\\\\_NET
 subnet 192.168.81.0 255.255.255.0
 nat (inside,outside) dynamic interface

! ===== ACCESS RULES =====
! Allow only SMTP (port 25) inbound to ESA
access-list OUTSIDE\\\\\\\\\\\\\\\_IN extended permit tcp any host 192.168.81.99 eq 25
access-group OUTSIDE\\\\\\\\\\\\\\\_IN in interface outside

! Allow ESA outbound for Talos / DNS / updates
access-list INSIDE\\\\\\\\\\\\\\\_OUT extended permit tcp host 192.168.81.99 any eq 80
access-list INSIDE\\\\\\\\\\\\\\\_OUT extended permit tcp host 192.168.81.99 any eq 443
access-list INSIDE\\\\\\\\\\\\\\\_OUT extended permit udp host 192.168.81.99 any eq 53
access-list INSIDE\\\\\\\\\\\\\\\_OUT extended permit tcp host 192.168.81.99 any eq 25
access-group INSIDE\\\\\\\\\\\\\\\_OUT in interface inside
```

> ASA 8.3+ uses the \\\\\\\\\\\\\\\*\\\\\\\\\\\\\\\*real\\\\\\\\\\\\\\\*\\\\\\\\\\\\\\\* ESA IP (192.168.81.99) in the ACL, not the NAT address — already correct above.

\---

## 🧪 PHASE 5 — Test Scenarios

Start the SMTP tool on Kali:

```bash
cd \\\\\\\\\\\\\\\~/esa-lab-smtp-tester
python3 server.py
```

Open `index.html` in browser. **Point the SMTP target at `192.168.244.99`** (the NAT address) so traffic crosses the ASA.

### ✅ Test 1 — Clean email (mail flow)

```
SMTP:    192.168.244.99
Port:    25
From:    sender@gmail.com
To:      user@esa.local.com
Subject: Normal email test
Body:    load clean template
```

**Expected:** `250 OK` → appears in MailHog at `http://127.0.0.1:8025`

\---

### ❌ Test 2 — Invalid recipient (RAT test)

```
To: fakeuser@esa.local.com
```

**Expected:** `550 User unknown` — RAT rejected

\---

### ❌ Test 3 — Spam email (Anti-Spam test)

```
From:    winner@free-prize.ru
Subject: FREE MONEY WIN NOW URGENT!!!
Body:    load spam template
```

**Expected:** Caught by Anti-Spam → quarantine
Check: `GUI → Monitor → Quarantine`

\---

### ❌ Test 4 — Blacklist sender (HAT test)

```
GUI → Mail Policies → HAT Overview → Add 192.168.244.99 to BLACKLIST
```

**Expected:** `550 Connection rejected` — HAT blocks before processing

\---

### ❌ Test 5 — Phishing email (Outbreak Filters)

Load phishing template and send.

**Expected:** Caught by Outbreak Filters, URL checked by Talos → blocked

\---

## 📊 PHASE 6 — Monitor and Verify

```
CLI:  > tail mail\\\\\\\\\\\\\\\_logs

GUI:  Monitor → Mail Flow Summary
      Monitor → Message Tracking
      Monitor → Quarantine
```

\---

## 📋 Test Summary

|Test|Feature Tested|Expected Result|
|-|-|-|
|Clean email|Full mail flow|✅ Delivered|
|Fake recipient|RAT|❌ 550 Rejected|
|Spam keywords|Anti-Spam|❌ Quarantined|
|Blacklisted IP|HAT|❌ Connection dropped|
|Phishing link|Outbreak Filters|❌ Blocked|
|DLP data|DLP engine|❌ Quarantined|

\---

## 📦 Requirements

* Python 3
* Flask + Flask-CORS
* Kali Linux (dual NIC)
* Cisco ESA virtual appliance (VMware)
* PNetLab with Cisco ASA
* MailHog

\---

## ⚠️ Disclaimer

This tool is for **lab testing only**.
Only send to email addresses you own.
Built for educational purposes.

