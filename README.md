# WeChat for ChatGPT desktop

## For you (the publisher), once
1. Upload this folder to a new GitHub repository (keep the .github folder).
2. Actions > build > Run workflow.
3. Download the three zips and send people the one for their computer.
4. Test each on a real computer with WeChat before sending.

## For your users (send this part)
Needs: ChatGPT desktop app, and WeChat 4.x logged in on the same computer.
1. Right-click the zip and unzip it.
2. Windows: double-click install.bat (if warned: More info > Run anyway).
   Mac: double-click install.command (if blocked: System Settings > Privacy & Security > Open Anyway).
3. Follow the window, then restart ChatGPT, open Plugins > My plugins > WeChat.
4. Ask: "What are my unread WeChat messages?"

Privacy: anything ChatGPT looks up is sent to OpenAI, including what other people wrote to you.
Keys and decrypted copies are kept in the .wx-cli folder in your home folder. Never share it.
To remove: uninstall in ChatGPT, then delete .wx-cli and .codex/plugins/wechat.
