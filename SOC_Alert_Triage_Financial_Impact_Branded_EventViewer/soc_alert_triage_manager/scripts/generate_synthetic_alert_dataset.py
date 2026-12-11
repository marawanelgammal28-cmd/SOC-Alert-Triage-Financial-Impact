from __future__ import annotations
import csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
DATA.mkdir(parents=True, exist_ok=True)
FIELDS = [
    'alert_id', 'timestamp', 'source', 'username', 'host', 'source_ip',
    'event_type', 'description', 'severity_hint'
]

# All records are fictional. Public addresses are from documentation-only ranges;
# private addresses are synthetic RFC1918 lab addresses.
rows = [
    ('2026-12-09T07:42:11+00:00','Synthetic Identity Monitor','r.arden','VPN-EDGE-01','198.51.100.77','Repeated failed VPN authentication','Seven failed VPN sign-in attempts were recorded for r.arden from the same documentation-range source address within four minutes.','High'),
    ('2026-12-09T07:43:02+00:00','Synthetic Identity Monitor','r.arden','VPN-EDGE-01','198.51.100.77','Repeated failed VPN authentication','Additional password failures continued for the same account and source address; the activity exceeded the lab baseline.','High'),
    ('2026-12-09T07:44:19+00:00','Synthetic Identity Monitor','r.arden','VPN-EDGE-01','198.51.100.77','Successful login after failures','A successful VPN session followed repeated failures for r.arden from the same source address. Correlate with endpoint activity before disposition.','Critical'),
    ('2026-12-09T07:46:31+00:00','Synthetic MFA Monitor','r.arden','IDP-SERVICE-01','198.51.100.77','MFA push burst','Nine MFA approval prompts were generated for the same user in a short period. No approval decision is inferred by this alert.','High'),
    ('2026-12-09T07:51:44+00:00','Synthetic VPN Monitor','r.arden','WS-FIN-023','10.50.4.23','New remote session to workstation','The VPN session associated with r.arden opened a remote session to WS-FIN-023 shortly after the unusual authentication sequence.','High'),
    ('2026-12-09T07:55:08+00:00','Synthetic EDR','r.arden','WS-FIN-023','10.50.4.23','Suspicious PowerShell execution','PowerShell started with an encoded command-line argument on WS-FIN-023 outside the approved maintenance window.','Critical'),
    ('2026-12-09T07:56:40+00:00','Synthetic EDR','r.arden','WS-FIN-023','10.50.4.23','Malware-like behavior detected','The endpoint sensor detected a script behavior pattern associated with credential collection; the sample was contained in the simulation.','Critical'),
    ('2026-12-09T08:02:13+00:00','Synthetic File Monitor','r.arden','FS-FIN-01','10.50.4.23','Unusual finance share access','The account accessed multiple finance share directories from WS-FIN-023 shortly after the remote session began.','High'),

    ('2026-12-09T09:14:05+00:00','Synthetic File Monitor','d.marlow','FS-HR-02','10.50.6.31','Bulk HR document access','A user opened an unusually large number of HR documents outside the department baseline. Several files were marked sensitive in the synthetic inventory.','High'),
    ('2026-12-09T09:16:22+00:00','Synthetic File Monitor','d.marlow','FS-HR-02','10.50.6.31','Sensitive folder enumeration','The account enumerated payroll and employee-record folders in rapid succession. This event is correlated with the preceding bulk-access alert.','Medium'),
    ('2026-12-09T09:21:48+00:00','Synthetic Endpoint Monitor','d.marlow','WS-HR-044','10.50.6.44','Large archive created','A compressed archive containing files from the HR share was created on WS-HR-044. The archive requires analyst review.','High'),
    ('2026-12-09T09:27:16+00:00','Synthetic DLP Monitor','d.marlow','PROXY-EGRESS-02','203.0.113.61','Potential sensitive data transfer','A simulated outbound transfer matched a data-loss prevention rule for employee-record patterns. No actual personal data is present in this dataset.','Critical'),
    ('2026-12-09T09:28:03+00:00','Synthetic Network Sensor','d.marlow','PROXY-EGRESS-02','203.0.113.61','Unusual outbound transfer volume','Outbound traffic from the HR workstation subnet exceeded the synthetic hourly baseline and followed archive creation.','High'),
    ('2026-12-09T09:34:50+00:00','Synthetic Database Monitor','d.marlow','DB-HR-01','10.50.3.18','After-hours employee table query','A query against a restricted employee table was recorded outside the modeled business schedule. Review the account context and related file events.','High'),
    ('2026-12-09T09:39:27+00:00','Synthetic Endpoint Monitor','d.marlow','WS-HR-044','10.50.6.44','Removable storage mounted','A removable storage device was mounted shortly after the archive was created. The event is included for correlation and does not confirm copying.','Medium'),

    ('2026-12-10T06:18:09+00:00','Synthetic Identity Monitor','svc.deploy','APP-CORE-02','10.50.4.19','Unexpected administrator group change','The svc.deploy account was added to a privileged local group on APP-CORE-02 outside the deployment window.','Critical'),
    ('2026-12-10T06:20:41+00:00','Synthetic Linux Audit','svc.deploy','LINUX-BUILD-03','10.50.4.19','Privilege configuration modified','A sudoers configuration file changed during a session associated with svc.deploy. The change does not match the recorded lab maintenance schedule.','High'),
    ('2026-12-10T06:22:17+00:00','Synthetic Identity Monitor','svc.deploy','APP-CORE-02','10.50.4.19','New local account created','A new local account named lab_support2 was created on APP-CORE-02 and granted elevated rights.','High'),
    ('2026-12-10T06:25:56+00:00','Synthetic Endpoint Monitor','svc.deploy','APP-CORE-02','10.50.4.19','Privileged process spawned','A process on APP-CORE-02 executed with elevated privileges shortly after the group membership change.','High'),
    ('2026-12-10T06:31:12+00:00','Synthetic Network Sensor','svc.deploy','APP-CORE-02','10.50.4.19','Lateral administrative connection','A new administrative connection from APP-CORE-02 to DB-APP-01 followed the privilege changes.','Medium'),

    ('2026-12-10T08:04:33+00:00','Synthetic Network Sensor','net.ops','NET-SENSOR-04','192.0.2.88','High-volume DNS request pattern','A host generated a high volume of TXT DNS requests to a rare synthetic domain. Review query entropy and the source process.','High'),
    ('2026-12-10T08:07:02+00:00','Synthetic Network Sensor','net.ops','NET-SENSOR-04','192.0.2.88','Possible DNS tunneling behavior','Repeated DNS requests shared an unusual label pattern and destination. This alert is correlated with the preceding DNS-volume event.','Critical'),
    ('2026-12-10T08:17:45+00:00','Synthetic Firewall Monitor','unknown','FW-LAB-EDGE-01','203.0.113.88','Unusual outbound destination','A lab workstation subnet attempted repeated connections to a destination not present in the synthetic allowlist. Connections were blocked.','Medium'),
    ('2026-12-10T08:28:10+00:00','Synthetic Network Sensor','scan.agent','SCAN-NODE-01','10.50.8.12','Internal port sweep detected','A port sweep was detected from the approved vulnerability-scanner host during its scheduled lab scan window. This may be an expected scanner false positive.','Medium'),

    ('2026-12-10T10:02:14+00:00','Synthetic EDR','qa.runner','WS-ENG-014','10.50.7.14','Malware signature match in test package','The endpoint sensor flagged a harmless test artifact used by the university malware-awareness exercise. The package hash is listed in the synthetic test allowlist; analyst confirmation is required.','Medium'),
    ('2026-12-10T10:06:39+00:00','Synthetic EDR','qa.runner','WS-ENG-014','10.50.7.14','Suspicious file quarantined','A file from the approved malware-awareness exercise was quarantined. This may be a false positive because the host is the designated lab workstation.','Low'),
    ('2026-12-10T11:45:05+00:00','Synthetic Email Gateway','p.ellis','MAIL-USER-021','10.50.10.21','Phishing attachment blocked','An attachment in a simulated phishing message was blocked before delivery to the user mailbox.','Medium'),
    ('2026-12-10T11:47:52+00:00','Synthetic Email Gateway','p.ellis','MAIL-USER-021','10.50.10.21','User reported suspicious message','The mailbox user reported the same simulated message to the security mailbox after the gateway had blocked its attachment.','Low'),

    ('2026-12-10T13:00:00+00:00','Synthetic Patch Monitor','patch.svc','WS-OPS-005','10.50.2.5','Operating system update installed','A scheduled operating system security update completed successfully on WS-OPS-005. The change matches the approved maintenance record.','Low'),
    ('2026-12-10T13:16:25+00:00','Synthetic Backup Monitor','backup.svc','FS-OPS-01','10.50.2.20','Backup job accessed file share','The approved backup service read its normal set of files during the scheduled backup window. No unusual transfer volume was recorded.','Low'),
    ('2026-12-10T13:29:41+00:00','Synthetic Endpoint Monitor','inventory.svc','WS-OPS-005','10.50.2.5','Routine software inventory scan','The endpoint management agent completed its regular software inventory scan.','Low'),
    ('2026-12-10T14:03:18+00:00','Synthetic Identity Monitor','t.ren','SSO-GATEWAY-01','192.0.2.41','Single failed sign-in','One sign-in attempt failed for t.ren. The user subsequently authenticated successfully from the expected synthetic office subnet.','Low'),
    ('2026-12-10T14:11:06+00:00','Synthetic Identity Monitor','t.ren','SSO-GATEWAY-01','192.0.2.41','Expired password retry pattern','Three failed attempts occurred while the user was using an expired password. The identity service recorded a password reset shortly afterward.','Medium'),

    ('2026-12-11T06:32:44+00:00','Synthetic Database Monitor','report.svc','DB-REPORT-01','10.50.3.29','Scheduled reporting query','The reporting service executed its regular read-only aggregation query against the reporting database during its scheduled run.','Low'),
    ('2026-12-11T06:48:12+00:00','Synthetic Cloud Identity Monitor','c.woods','CLOUD-IAM-SIM','198.51.100.42','New OAuth application permission','A simulated OAuth application was granted broad mailbox-read permissions. Confirm whether the permission was requested and approved.','High'),
    ('2026-12-11T07:02:59+00:00','Synthetic Cloud Identity Monitor','c.woods','CLOUD-IAM-SIM','198.51.100.42','Cloud login from uncommon network','A cloud sign-in for c.woods originated from a documentation-range address not seen in the user baseline. Correlate with the OAuth permission event.','Medium'),
    ('2026-12-11T07:26:30+00:00','Synthetic File Monitor','a.kent','FS-LEGAL-01','10.50.6.90','Repeated access denied to restricted folder','The account repeatedly attempted to access a restricted legal archive and received access-denied responses.','Medium'),
    ('2026-12-11T07:41:08+00:00','Synthetic EDR','m.banks','WS-OPS-032','10.50.2.32','Endpoint protection service stopped','Endpoint protection reported a brief service stop on WS-OPS-032. The service restarted automatically; check whether this was planned maintenance.','High'),
]

records = []
for index, row in enumerate(rows, start=1):
    timestamp, source, username, host, source_ip, event_type, description, severity = row
    records.append({
        'alert_id': f'ALT-SYN-{index:03d}',
        'timestamp': timestamp,
        'source': source,
        'username': username,
        'host': host,
        'source_ip': source_ip,
        'event_type': event_type,
        'description': description,
        'severity_hint': severity,
    })

csv_path = DATA / 'alerts.csv'
json_path = DATA / 'alerts.json'
with csv_path.open('w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction='raise')
    writer.writeheader()
    writer.writerows(records)
with json_path.open('w', encoding='utf-8') as f:
    json.dump({'alerts': records}, f, ensure_ascii=False, indent=2)
    f.write('\n')

# Report concise inventory for QA/documentation update.
from collections import Counter
severity_counts = Counter(item['severity_hint'] for item in records)
print(f'Created {len(records)} records')
print(f'CSV: {csv_path} ({csv_path.stat().st_size} bytes)')
print(f'JSON: {json_path} ({json_path.stat().st_size} bytes)')
print(f'Severity counts: {dict(severity_counts)}')
print('Fields:', ', '.join(FIELDS))
