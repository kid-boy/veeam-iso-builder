# Support and verification matrix

The official pages below were consulted on 2026-12-13. “Officially Supported” describes a documented vendor mechanism, not Veeam support for this third-party project. The current pages say content applies to build 13.2.0.193. Older 13.x builds need their matching documentation and testing.

| Feature | Classification | Evidence / implementation |
|---|---|---|
| VSA unattended install via separate `cidata`, `veeam-vbr-autoinstall.json`, `user-data`, `meta-data`, optional `network-config` | Officially Supported | [VSA 13](https://helpcenter.veeam.com/docs/vbr/userguide/deployment_linux_automated_deployment.html?ver=13); generated seed structure tested, Veeam install not tested |
| VIA unattended install via `veeam-proxy-autoinstall.json` | Officially Supported | [VIA 13](https://helpcenter.veeam.com/docs/vbr/userguide/linux_infrastructure_appliance_unattended.html?ver=13); role and single-disk settings use VIA-specific parameters |
| VSA/VIA `veeamadmin`, `veeamso`, `isPasswordCrypted` | Officially Supported | [VSA parameters](https://helpcenter.veeam.com/docs/vbr/userguide/deployment_linux_silent_deploy_answer_file.html?ver=13), [VIA parameters](https://helpcenter.veeam.com/docs/vbr/userguide/linux_infrastructure_appliance_answer_file.html?ver=13); application/target hash interoperability not yet tested |
| MFA secret provided in answer file | Officially Supported | Veeam documents `mfaSecretKey`, but the UI/CLI deliberately use enrollment on first login and do not embed a secret |
| Timezone `Asia/Seoul`, DHCP or static MAC-matched networking | Officially Supported | Veeam documentation; first NIC selection by device enumeration is Not Verified, so a MAC is required for static networking |
| NTP server required | Not Officially Supported | The documented NTP section is optional. It is written only when NTP servers are specified. `servers` and `runSync` match the [13.2 example on Veeam Community](https://community.veeam.com/blogs-and-podcasts-57/veeam-software-appliance-v13-2-unattended-deployment-14427), consulted 2026-12-30. That example also shows `strict`, whose meaning is not explained there, so this tool omits it. Behavior on a real appliance is Not Verified. Time synchronization is needed for reliable MFA. |
| VSA/VIA original ISO remastering | Not Officially Supported | No appliance remaster option is implemented; use documented separate media |
| Windows VBR silent install with PostgreSQL | Officially Supported | [Veeam 13](https://helpcenter.veeam.com/docs/vbr/userguide/silent_mode_vbr.html?ver=13), using the user's original template and `Veeam.Silent.Install.exe`; actual installation Not Verified |
| Microsoft `Autounattend.xml` separate from Veeam answer | Officially Supported | [Microsoft](https://learn.microsoft.com/windows-hardware/manufacture/desktop/automate-windows-setup?view=windows-11); default generated answer is deliberately incomplete |
| FirstLogonCommands starts the silent installer | Technically Possible | [Microsoft](https://learn.microsoft.com/windows-hardware/customize/desktop/unattend/microsoft-windows-shell-setup-firstlogoncommands); UAC/login can require interaction; product behavior Not Verified |
| Ubuntu Server `autoinstall.yaml` at ISO root | Officially Supported | [Canonical](https://canonical-subiquity.readthedocs-hosted.com/en/latest/tutorial/providing-autoinstall.html); boot replay tested with synthetic fixture and genuine Ubuntu Server 24.04.3 amd64 media; QEMU reached GRUB in BIOS and UEFI and the kernel in UEFI; installation not tested |
| VSA/VIA BIOS installation | Not Verified | Current unattended docs require UEFI; program makes no BIOS compatibility claim |
| Debian custom/preseed, arbitrary distributions | Not Verified | Not implemented |
| Ubuntu firmware boot to GRUB | Technically Possible | Genuine Ubuntu 24.04.3 custom ISO reached GRUB under QEMU BIOS and UEFI; full installation not verified |
| Secure Boot and actual Veeam product install | Not Verified | No Veeam vendor ISO was available during tests |
