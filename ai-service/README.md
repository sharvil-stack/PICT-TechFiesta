# Paali AI service

This folder is the Python AI service for the integrated Paali application. For complete setup, configuration, startup commands, frontend instructions and known integration limits, follow the **project-root `README.md`**.

The integrated configuration uses the Spring Boot backend (`MOCK_CORE=false`). The `mock_core/` folder remains available for isolated AI-service development and tests, but do not start it during the integrated setup because Spring Boot already uses port 8080.
