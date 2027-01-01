![](https://user-images.githubusercontent.com/47793918/233812617-beab2e71-57b9-479e-8bff-c3931347ca40.png)

# OpenRivian

This fork adds Rivian companion software on top of AdventurePilot. `dev` is not a direct copy of the AdventurePilot prebuilt.

## Branch topology

- `dev-clean`: AdventurePilot `dev-src`, the source branch behind the installable AdventurePilot `dev` prebuilt, plus this fork's sync workflow and this README. Feature commits do not land here. The nightly workflow reapplies this overlay when `dev-src` moves.
- `x-*`: Feature branches, each cut from the current `dev-clean`. The `x-` prefix sorts them after the main branches and immediately before the archived `z-*` branches. Merge order is `x-branding`, then `x-tailscale`, then `x-mqtt`.
- `dev`: The branch for the comma. GitHub Actions rebuilds it from `dev-clean`, then merges the `x-*` branches in that order.
- `z-*`: Archived fork branches. They stay available and sort last in the branch switcher. They are not the development base.

AdventurePilot `dev` is an orphan prebuilt. This fork tracks `dev-src`, the same way the old `clean` branch tracked AdventurePilot `stg-src`.

## Current status

- `x-branding`: OpenRivian logo on the startup spinner. This is the first feature merged into `dev`.
- `x-tailscale`: Tailscale installed under `/data/tailscale`, with a QR login on the comma screen. A second mode accepts a control plane URL and auth token, for Tailscale or Headscale. This merges after branding.
- `x-mqtt`: Publishes decoded openpilot messages to the MQTT broker on EV Play, port 1883. The paho client is included in the repo. By default the comma looks up the Tailscale device named `EVPlay`. Set `OpenRivianMqttHost` to use a different broker address, and `OpenRivianMqttPort` if the port is not 1883. This merges after Tailscale.
- Still archived, not yet ported: dashboard, web HUD, CAN debug tools, and crawl.

JetLink comes from AdventurePilot `dev-src` (JetLink 0.11.1). The older fork JetLink 0.9 port is archived and is not being carried forward.

To add another feature, branch from `dev-clean`, name it `x-<feature>`, and add that branch to the merge list in `.github/workflows/sync_dev_clean.yml` in the order it should land.

## Previous clean workflow

The old layout was:

1. `clean` mirrored AdventurePilot `stg-src`.
2. Feature branches (`api`, `mqtt`, `web-dashboard`) were tested, merged into `dev-test`, and promoted to `dev` after approval.
3. `dev` was the branch in the car.

That `stg-src` sync is retired. The same split remains: a clean upstream branch, GitHub Actions that apply this fork's changes, and a `dev` branch produced by those Actions.

## 🌞 What is sunnypilot?
[sunnypilot](https://github.com/sunnyhaibin/sunnypilot) is a fork of comma.ai's openpilot, an open source driver assistance system. sunnypilot offers the user a unique driving experience for over 300+ supported car makes and models with modified behaviors of driving assist engagements. sunnypilot complies with comma.ai's safety rules as accurately as possible.

## 💭 Join our Community Forum
Join the official sunnypilot community forum to stay up to date with all the latest features and be a part of shaping the future of sunnypilot!
* https://community.sunnypilot.ai/

## Documentation
https://docs.sunnypilot.ai/ is your one stop shop for everything from features to installation to FAQ about the sunnypilot

## 🚘 Running on a dedicated device in a car
First, check out this list of items you'll need to [get started](https://community.sunnypilot.ai/t/getting-started-using-sunnypilot-in-your-supported-car/251).

## Installation
Next, refer to the sunnypilot community forum for [installation instructions](https://community.sunnypilot.ai/t/read-before-installing-sunnypilot/254), as well as a complete list of [Recommended Branch Installations](https://community.sunnypilot.ai/t/recommended-branch-installations/235).

## 🎆 Pull Requests
We welcome both pull requests and issues on GitHub. Bug fixes are encouraged.

Pull requests should be against the most current `master` branch.

## 📊 User Data

By default, sunnypilot uploads the driving data to comma servers. You can also access your data through [comma connect](https://connect.comma.ai/).

sunnypilot is open source software. The user is free to disable data collection if they wish to do so.

sunnypilot logs the road-facing camera, CAN, GPS, IMU, magnetometer, thermal sensors, crashes, and operating system logs.
The driver-facing camera and microphone are only logged if you explicitly opt-in in settings.

By using this software, you understand that use of this software or its related services will generate certain types of user data, which may be logged and stored at the sole discretion of comma. By accepting this agreement, you grant an irrevocable, perpetual, worldwide right to comma for the use of this data.

## Licensing

sunnypilot is released under the [MIT License](LICENSE). This repository includes original work as well as significant portions of code derived from [openpilot by comma.ai](https://github.com/commaai/openpilot), which is also released under the MIT license with additional disclaimers.

The original openpilot license notice, including comma.ai’s indemnification and alpha software disclaimer, is reproduced below as required:

> openpilot is released under the MIT license. Some parts of the software are released under other licenses as specified.
>
> Any user of this software shall indemnify and hold harmless Comma.ai, Inc. and its directors, officers, employees, agents, stockholders, affiliates, subcontractors and customers from and against all allegations, claims, actions, suits, demands, damages, liabilities, obligations, losses, settlements, judgments, costs and expenses (including without limitation attorneys’ fees and costs) which arise out of, relate to or result from any use of this software by user.
>
> **THIS IS ALPHA QUALITY SOFTWARE FOR RESEARCH PURPOSES ONLY. THIS IS NOT A PRODUCT.
> YOU ARE RESPONSIBLE FOR COMPLYING WITH LOCAL LAWS AND REGULATIONS.
> NO WARRANTY EXPRESSED OR IMPLIED.**

For full license terms, please see the [`LICENSE`](LICENSE) file.

## 💰 Support sunnypilot
If you find any of the features useful, consider becoming a [sponsor on GitHub](https://github.com/sponsors/sunnyhaibin) to support future feature development and improvements.


By becoming a sponsor, you will gain access to exclusive content, early access to new features, and the opportunity to directly influence the project's development.


<h3>GitHub Sponsor</h3>

<a href="https://github.com/sponsors/sunnyhaibin">
  <img src="https://user-images.githubusercontent.com/47793918/244135584-9800acbd-69fd-4b2b-bec9-e5fa2d85c817.png" alt="Become a Sponsor" width="300" style="max-width: 100%; height: auto;">
</a>
<br>

<h3>PayPal</h3>

<a href="https://paypal.me/sunnyhaibin0850" target="_blank">
<img src="https://www.paypalobjects.com/en_US/i/btn/btn_donateCC_LG.gif" alt="PayPal this" title="PayPal - The safer, easier way to pay online!" border="0" />
</a>
<br></br>

Your continuous love and support are greatly appreciated! Enjoy 🥰

<span>-</span> Jason, Founder of sunnypilot
