<div align="center">

# 🔐 Cisco ESA Email Security Lab

### with ASA Firewall · PNetLab · Custom SMTP Tester

`Cisco ESA` · `ASA Firewall` · `SMTP` · `Anti-Spam` · `HAT / RAT` · `Outbreak Filters` · `MailHog`

![Cisco](https://img.shields.io/badge/Cisco-1BA0D7?style=for-the-badge&logo=cisco&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Kali](https://img.shields.io/badge/Kali_Linux-557C94?style=for-the-badge&logo=kalilinux&logoColor=white)
![Status](https://img.shields.io/badge/Status-Working-success?style=for-the-badge)

*A full lab to deploy, test, and break Cisco Email Security Appliance (ESA) defenses — built for CCNP Security SCOR 350-701 study.*

</div>

---

## 🏢 What This Lab Does

Email is still the most common way attackers get into a network. This lab puts a **Cisco ESA (Email Security Appliance)** behind an **ASA firewall** and uses a **custom SMTP tester** to prove the email defenses actually work — not just on paper.

Mail from an outside sender crosses the ASA, hits the ESA mail gateway, gets filtered by anti-spam / HAT / RAT / outbreak policies, and clean mail is delivered to a **MailHog** inbox on the inside network.

---

## 🗺️ Topology

```text
     OUTSIDE — VMnet8                            INSIDE — VMnet1
     192.168.244.0/24                            192.168.81.0/24

  +-------------------+                       +-------------------+
  |   Kali (eth0)     |                       |    Cisco ESA      |
  |   SMTP sender     |                       |   192.168.81.99   |
  |  192.168.244.142  |                       +---------+---------+
  +---------+---------+                                 |
            |                                           | delivers clean mail
            |  sends SMTP to 192.168.244.99 (NAT)       v
            v                                 +-------------------+
  +-------------------+   inside .81.100      |   Kali (eth1)     |
  |        ASA        |---------------------->|   MailHog inbox   |
  | out 192.168.244.225                       |  192.168.81.206   |
  | in  192.168.81.100   crosses firewall     +-------------------+
  +-------------------+
```

> **Kali uses two NICs** — one on the outside (the SMTP sender) and one on the inside (the MailHog inbox).

| Device | Interface | IP | Role |
|--------|-----------|----|----|
| Kali (sender) | eth0 / VMnet8 | `192.168.244.142` | Outside SMTP sender |
| ASA | outside | `192.168.244.225` | Firewall edge |
| ASA | inside | `192.168.81.100` | Inside gateway |
| ASA NAT | — | `192.168.244.99` | Public mail address → ESA |
| Cisco ESA | Data 1 | `192.168.81.99` | Mail gateway |
| Kali (MailHog) | eth1 / VMnet1 | `192.168.81.206` | Inside inbox |

---

## 📁 Project Structure

```
esa-lab-smtp-tester/
├── server.py            ← Python Flask backend (real SMTP)
├── index.html           ← Frontend UI (email composer)
├── requirements.txt     ← Python dependencies
├── README.md            ← This file
└── Cisco_ESA_Guide.pdf  ← ESA study guide
```

---

## ⚙️ Installation

```bash
cd esa-lab-smtp-tester
pip install -r requirements.txt --break-system-packages
python3 server.py
```

Then open `index.html` in your browser.

---

## 🌐 PHASE 0 — Kali Dual-NIC Setup

In VMware, add a second network adapter to Kali:

```
Adapter 1 → VMnet8   (outside / sender)
Adapter 2 → VMnet1   (inside / MailHog inbox)
```

Assign the IPs on Kali:

```bash
ip addr show                                # find interface names

ip addr add 192.168.244.142/24 dev eth0     # sender  (outside)
ip addr add 192.168.81.206/24  dev eth1     # MailHog (inside)
```

---

## 🔍 PHASE 1 — Network Verification

```bash
ping 192.168.244.99     # ASA outside (NAT address)
ping 192.168.81.99      # ESA (through ASA)
```

> ✅ Both must reply before continuing.

---

## 📧 PHASE 2 — ESA Configuration

### Login to the ESA GUI

```
Browser:  https://192.168.81.99
Username: admin
Password: ironport
```

### Configure the Listener

```
GUI → Network → Listeners → Add Listener

Name:      InboundMail
Interface: Data 1 (192.168.81.99)
Port:      25
Type:      Public
```

### Configure RAT (Recipient Access Table)

```
GUI → Network → Listeners → InboundMail → Recipient Access Table

Address: esa.local.com   Action: Accept
Address: ALL             Action: Reject
```

### Configure HAT (Host Access Table)

```
GUI → Network → Listeners → InboundMail

Sender group: BLACKLIST  → Policy: REJECT
Sender group: WHITELIST  → Policy: TRUSTED
```

### Configure SMTP Route (deliver clean mail to MailHog)

```
GUI → Network → SMTP Routes → Add route:

Domain:      esa.local.com
Destination: 192.168.81.206   (Kali inside / MailHog)
Port:        25
```

> ⚠️ **Gotcha — set the ESA default gateway.** The ESA receives Kali's connection but, without a gateway, has no route to send the reply back — so the TCP handshake never completes and the port reads CLOSED.
>
> On the ESA CLI, run `setgateway`, enter **`192.168.81.100`** (the ASA inside interface) as the default gateway, then `commit`.

---

## 📬 PHASE 3 — MailHog on Kali (the inbox)

```bash
apt install golang -y
go install github.com/mailhog/MailHog@latest

# Bind SMTP to port 25 so the whole lab uses one port
sudo ~/go/bin/MailHog -smtp-bind-addr 0.0.0.0:25 &
```

🌐 Open the inbox: `http://127.0.0.1:8025`

> **Note:** MailHog defaults to SMTP port 1025. The flag above forces port 25 to match the rest of the lab.

---

## 🛡️ PHASE 4 — ASA Configuration

```cisco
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
object network ESA_SERVER
 host 192.168.81.99
 nat (inside,outside) static 192.168.244.99 service tcp smtp smtp

! ===== PAT — inside reaching internet (Talos, DNS, updates) =====
object network INSIDE_NET
 subnet 192.168.81.0 255.255.255.0
 nat (inside,outside) dynamic interface

! ===== ACCESS RULES =====
! Allow only SMTP (port 25) inbound to the ESA
access-list OUTSIDE_IN extended permit tcp any host 192.168.81.99 eq 25
access-group OUTSIDE_IN in interface outside

! Allow the ESA outbound for Talos / DNS / updates
access-list INSIDE_OUT extended permit tcp host 192.168.81.99 any eq 80
access-list INSIDE_OUT extended permit tcp host 192.168.81.99 any eq 443
access-list INSIDE_OUT extended permit udp host 192.168.81.99 any eq 53
access-list INSIDE_OUT extended permit tcp host 192.168.81.99 any eq 25
access-group INSIDE_OUT in interface inside
```

> **ASA 8.3+** uses the **real** ESA IP (`192.168.81.99`) in the ACL, not the NAT address — already correct above.

---

## 🧪 PHASE 5 — Test Scenarios

Start the SMTP tool on Kali:

```bash
cd ~/esa-lab-smtp-tester
python3 server.py
```

Open `index.html` in the browser. **Point the SMTP target at `192.168.244.99`** (the NAT address) so traffic crosses the ASA.

### ✅ Test 1 — Clean Email (mail flow)

```
SMTP:    192.168.244.99
Port:    25
From:    sender@gmail.com
To:      user@esa.local.com
Subject: Normal email test
Body:    clean template
```

**Expected:** `250 OK` → message appears in MailHog at `http://127.0.0.1:8025`

### ❌ Test 2 — Invalid Recipient (RAT)

```
To: fakeuser@esa.local.com
```

**Expected:** `550 User unknown` — rejected by the RAT

### ❌ Test 3 — Spam Email (Anti-Spam)

```
From:    winner@free-prize.ru
Subject: FREE MONEY WIN NOW URGENT!!!
Body:    spam template
```

**Expected:** caught by Anti-Spam → quarantined (`GUI → Monitor → Quarantine`)

### ❌ Test 4 — Blacklisted Sender (HAT)

```
GUI → Mail Policies → HAT Overview → add 192.168.244.99 to BLACKLIST
```

**Expected:** `550 Connection rejected` — HAT blocks before processing

### ❌ Test 5 — Phishing Email (Outbreak Filters)

Load the phishing template and send.

**Expected:** caught by Outbreak Filters, URL checked by Talos → blocked

---

## 📊 PHASE 6 — Monitor & Verify

```
CLI:  > tail mail_logs

GUI:  Monitor → Mail Flow Summary
      Monitor → Message Tracking
      Monitor → Quarantine
```

---

## 📋 Test Summary

| Test | Feature Tested | Expected Result |
|------|----------------|-----------------|
| Clean email | Full mail flow | ✅ Delivered |
| Fake recipient | RAT | ❌ 550 Rejected |
| Spam keywords | Anti-Spam | ❌ Quarantined |
| Blacklisted IP | HAT | ❌ Connection dropped |
| Phishing link | Outbreak Filters | ❌ Blocked |
| DLP data | DLP engine | ❌ Quarantined |

---

## 📦 Requirements

- Python 3 (Flask + Flask-CORS)
- Kali Linux (dual NIC)
- Cisco ESA virtual appliance (VMware)
- PNetLab with Cisco ASA
- MailHog

---

## ⚠️ Disclaimer

This tool is for **lab testing only**. Only send to email addresses you own. Built for educational purposes.

---

<div align="center">

## 🏆 Why This Lab Stands Out

Most network labs stop at the firewall. This one covers **email security** — the layer most engineers never touch.

| Domain | Demonstrated |
|--------|--------------|
| **Email Security** | Cisco ESA, HAT, RAT, anti-spam, outbreak filters |
| **Firewall** | ASA NAT, ACLs, security levels |
| **Validation** | Custom SMTP tester proving each policy |
| **Real Tooling** | Python/Flask app + MailHog inbox |

**From SMTP flow to firewall segmentation — email security, hands-on.**

</div>
