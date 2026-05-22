🛠️ Troubleshooting Notes (Lab Build Log)

Issues hit while building this lab and how they were solved:


**1. Can't ping ASA's own interface but traffic still passes**



Cause: ASA blocks ICMP to its own interfaces by default.

Fix: icmp permit any inside / icmp permit any outside. 



Note: ping failing does NOT mean mail fails — ICMP and TCP/25 are separate**.**



**2. ASDM (HTTPS) wouldn't connect**



Fix:



http server enable

http 192.168.81.0 255.255.255.0 inside

username Admin password cisco123 privilege 15

aaa authentication http console LOCAL





**3. Mail worked direct to MailHog but not through the ESA**



**Diagnosis used:** 



**timeout 5 bash -c "echo > /dev/tcp/<ip>/25" to test port 25 on Kali**



**packet-tracer input outside tcp <src> <port> <natip> 25 on the ASA.**



Cause chain: (a) ESA listener not committed, (b) ESA had no default gateway so replies couldn't return through the NAT.

Fix: bind listener to the .99 interface and Commit Changes; set ESA gateway:





 > setgateway

 → 192.168.81.100   (ASA inside)

 > commit





**4. Mail reaches ESA but is rejected — FINAL BLOCKER**



Log showed: ICID x from address ... rejected due to evaluation license expiry.

Meaning: the full path (Kali → ASA → ESA) works correctly; the ESA's evaluation license has expired, so it rejects all mail. Anti-Spam / AMP / Outbreak Filters / Talos also require a valid license.

Fix: request a free 45-day demo license from Cisco (licensing@cisco.com with the appliance VLN) and load it via loadlicense.



Key takeaway

The network and firewall configuration were proven correct end-to-end via packet-tracer, show conn, and tail mail\_logs. The only remaining blocker is ESA licensing — an administrative step, not a configuration issue. HAT (manual blacklist) and RAT (explicit recipients) can be demonstrated without a license; content scanning (Anti-Spam, AMP, Outbreak, Talos reputation) requires one.

