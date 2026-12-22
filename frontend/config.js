/* CultivAI frontend runtime configuration.
   LOCAL: these defaults work with the included start-local.cmd launcher.
   DEPLOY: replace with the public HTTPS URLs of your Spring Boot and AI services.
   Do not put database passwords, JWT secrets, or provider API keys in this file.
*/
window.CULTIVAI_CONFIG = Object.freeze({
  API_BASE_URL: 'https://pict-techfiesta.onrender.com',
  AI_BASE_URL: 'https://pict-techfiesta-1.onrender.com'
});
