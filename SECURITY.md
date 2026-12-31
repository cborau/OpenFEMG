# Security and privacy

OpenFEMG is an experimental desktop application. It has no account authentication, clinical access control, database encryption or hosted sync service. Anyone with access to the operating-system account or data directory may be able to read or edit every profile. Use separate OS accounts and protected storage where access must be separated.

## Keep personal data local

- Prefer pseudonyms and leave out unnecessary free text. Treat numerical movement traces, calibration references, EMG, logs, notes, exercise names and dates as sensitive. The [data guide](docs/architecture.md#session-files) lists the stored fields.
- Camera frames and full landmarks are processed in memory. OpenFEMG does not write or upload video. The model setup command contacts Google's download host and verifies a pinned checksum. It needs no patient input. Application use after setup does not require a cloud service.
- Store data outside source control and shared folders. Protect exports and backups separately. Closing a session or deleting its local row cannot recall an export. Keep the application closed during backup or restore. Only open data folders from trusted sources.
- A BLE advertising name and characteristic UUID do not authenticate a device. Isolate the intended bridge, check the signal source and follow local rules for radio privacy. Do not rely on this prototype for confidential wireless transmission.
- The [electrical precautions](docs/hardware.md) apply even during debugging. Never debug over USB or use mains-powered instruments with electrode leads attached to a person.

## Report a problem

For ordinary reproducible bugs use the simulator and synthetic data. Do not post personal details, recordings, photographs, device addresses, credentials or full logs. For a security or privacy issue, use [GitHub private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability) if the repository offers **Report a vulnerability**. Otherwise ask the maintainer for a private channel without disclosing details publicly. Include affected versions and a minimal synthetic reproduction.
