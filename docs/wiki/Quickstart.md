# Quickstart

Short entry; behavior and limits live in [Onboarding](https://github.com/mfahsold/lixity/blob/main/docs/ONBOARDING.md)
and the [workspace manual](https://github.com/mfahsold/lixity/blob/main/docs/WORKSPACE.md).

## 1. Download and install the Lixity desktop preview

Choose the desktop preview download for your computer and follow its setup steps.
[Desktop preview downloads](https://lixity.de/guides/installation.html#desktop) ·
[macOS](https://lixity.de/guides/installation.html#macos) ·
[Windows x64](https://lixity.de/guides/installation.html#windows) ·
[Linux x64](https://lixity.de/guides/installation.html#linux)

## 2. Starting the workbench

Open Lixity from Applications on macOS, the Start menu on Windows or the
applications menu on Linux. If you chose an AppImage, open it from the folder
where you saved it. On systems without a compatible desktop build, use the
[local browser app and CLI](https://lixity.de/guides/installation.html#install).

## 3. Opening a manuscript

Connect an existing project, import a copy or start a new manuscript. On the
desktop or local browser welcome screen, **Try the example offline** creates
an editable sample in `~/Lixity/warehouse-4`. To reopen a copy you already
created, choose **Open a project folder**.
[Choose your starting point](https://github.com/mfahsold/lixity/blob/main/docs/ONBOARDING.md#choose-your-starting-point)

To explore from your browser, try the
[read-only demo](https://lixity.de/demo/report.html) or
[edit a passage in the sandbox](https://lixity.de/sandbox/index.html?lang=en).

## 4. The three main workspaces

In **Manuscript**, open **Paragraph details → Explain this passage** on a
marked passage. Return to the text and choose **Write** when you are ready.
**Research** holds sources, claims and dossiers. **Project** holds settings and
project structure. Find the actions in the
[workspace manual](https://github.com/mfahsold/lixity/blob/main/docs/WORKSPACE.md).

## 5. Verify the installed build

Desktop: open **Tools → System Status & Extensions** and compare **Build** with
the release or rollout receipt.

CLI or browser app:

```sh
lixity --version
lixity doctor --json
```

Compare the reported version with [the latest release](https://github.com/mfahsold/lixity/releases/latest).
If the commands differ, check the [installation manual](https://github.com/mfahsold/lixity/blob/main/docs/INSTALLATION.md#refresh-a-checkout-or-a-packaged-service) before continuing.
