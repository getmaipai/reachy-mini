---
title: "Add a phone hotspot as a second network"
type: how-to
audience: user
---
# Add a phone hotspot as a second network

Save your phone hotspot on the robot so it can work away from home. The robot picks home Wi-Fi when it can and the phone when it cannot. It takes about 5 minutes, and you need a computer that can SSH to the robot.

## Before you start

1. Turn on Personal Hotspot on your phone and keep it near the robot.
2. Open Personal Hotspot and leave that screen open. An iPhone stops broadcasting when it is idle.
3. Write down the hotspot name and password. Copy the name exactly. An iPhone name often has a curly apostrophe, as in Jesse’s iPhone, and a straight one will not match.

## Save the hotspot

1. On your computer, sign in to the robot: `ssh pollen@reachy-mini.local`
2. Save the hotspot with a low priority. Replace the name and password:

```bash
sudo nmcli connection add type wifi ifname wlan0 con-name phone-hotspot ssid "HOTSPOT NAME" wifi-sec.key-mgmt wpa-psk wifi-sec.psk "PASSWORD" connection.autoconnect-priority 10
```

3. Give your home network a higher priority. Replace `HOME` with its saved name:

```bash
sudo nmcli connection modify "HOME" connection.autoconnect-priority 100
```

4. Check both: `nmcli -f NAME,AUTOCONNECT-PRIORITY connection show`

You will see `HOME` at 100 and `phone-hotspot` at 10.

## What to expect

- The robot picks the highest priority network it can see when it connects. Turned on at home, it uses home Wi-Fi.
- Away from home, it uses the phone hotspot.
- A robot already on the hotspot stays there until that link drops, even when home Wi-Fi comes back. Turn the robot off and on to move it home.
- The robot does not move to a closer access point on its own. If it holds a far one, the fix is on your router. See the [developer notes](../../dev/agent/wifi.md).

## Guest networks: locked down

On Wi-Fi you do not own (a friend's house, an office), the robot locks itself down. It closes every door except Tailscale, so nobody on that network can open a connection to it, and a port scan from that network finds nothing open. You still reach it, and it still reaches Home, through Tailscale.

1. In `agent.env`, set `AGENT_TRUSTED_NETWORKS` to the saved Wi-Fi names you trust, for example `"HomeWifi MyPhone"`. Empty means the lockdown is off.
2. Deploy the kit. The robot now treats any other saved or new Wi-Fi as a guest network.
3. Tailscale must be joined first. On a guest network it is the only way in.

What still works on a guest network: Home over Tailscale, SSH over Tailscale, and everything that runs on the robot alone (faces, sounds, saved phrases). What does not: a page that asks you to log in first (hotels, airports). Use the phone hotspot there. The owner of that network can still see that a Tailscale connection exists, but not what is inside it.

The lockdown lifts when the robot joins a trusted network. A guest network never loosens it. To check it, run `55-guest.sh status` from the kit's `system` folder on the robot.

## If it does not connect

- **"The Wi-Fi network could not be found."** The name does not match, or the phone is not broadcasting. Open Personal Hotspot on the phone, then run `nmcli device wifi list` and copy the name from there.
- **The robot disappears from your network.** Turn it off, wait 2 minutes, and turn it on. It should rejoin home Wi-Fi.

## See also

- [Fix a problem](troubleshooting.md)
- [Change the settings](settings.md)
