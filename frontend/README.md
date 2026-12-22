# CultivAI frontend

Deploy the contents of this folder as a static website. The inline dashboard code is in `index.html`; `app-integration.js` connects it to Spring Boot and the AI service; `farm-intro-bg.jpg` is the intro-screen background.

Before production deploy, update the two HTTPS service URLs in `config.js`. The frontend must be hosted over HTTPS and must use HTTPS backend/AI URLs. No private keys or database credentials belong in this folder.
