Phone & Laptop Sharing — Xubuntu
================================
One-time system installation (run in your normal laptop terminal):
  sudo /home/jo/.local/lib/phone-laptop-sharing/install-system.sh

Open Phone & Laptop Sharing from the desktop or XFCE application menu.
Choose Hotspot, Local Wi-Fi, Internet, Stop sharing or Status. Each change asks for
administrator authorization. Status can also request authorization to read UFW.

Hotspot
1. Connect to Galaxy S23 FE C3D8 and start Material Files FTP server.
2. Select Hotspot. Thunar opens the phone's FTP storage.
3. In Material Files on the phone, connect to the displayed laptop address
   with SFTP, port 22, username jo and your laptop login password.

Local Wi-Fi
1. Connect both devices to the same trusted Wi-Fi network.
2. Start Material Files FTP Server and note the phone's local Wi-Fi IP.
3. Select Local Wi-Fi and enter that IP. Use the displayed laptop IP for
   SFTP in Material Files. Client isolation on some networks blocks access.

Internet
1. Connect both devices to the internet and turn on Tailscale on the phone.
2. Start Material Files FTP server and select Internet on the laptop.
3. Use SFTP host 100.98.126.46, port 22, user jo on the phone, or the
   address displayed by the launcher. Phone FTP is at 100.107.77.71:2121.

Stop sharing stops the utility's SSH service, disconnects Tailscale and
stops tailscaled, and removes its tagged UFW rules. Internet mode starts
tailscaled again. Boot settings are unchanged. Stop the phone's FTP server separately.
The normal SSH service/socket, UFW settings, and RQuickShare are untouched.
The utility's separate SSH service accepts only SFTP from the selected phone
address and listens only on the selected laptop address. It is not enabled
at boot. No passwords are stored.

The hotspot gateway and laptop address are discovered each time. The laptop's
.local name resolves on this laptop, but Android compatibility has not been
verified. Use the displayed IP address.

Uninstall
  sudo /home/jo/.local/lib/phone-laptop-sharing/uninstall-system.sh
  rm -f /home/jo/Desktop/phone-laptop-sharing.desktop /home/jo/.local/share/applications/phone-laptop-sharing.desktop
  rm -rf /home/jo/.local/lib/phone-laptop-sharing

The system uninstaller stops sharing and disconnects laptop Tailscale.
