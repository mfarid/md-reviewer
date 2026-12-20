FROM mdreader-frontend-tests:local AS dependencies
FROM mcr.microsoft.com/playwright:v1.60.0-noble@sha256:9bd26ad900bb5e0f4dee75839e957a89ae89c2b7ab1e76050e559790e946b948
WORKDIR /checks
COPY --from=dependencies /web/node_modules/playwright node_modules/playwright
COPY --from=dependencies /web/node_modules/playwright-core node_modules/playwright-core
COPY web/tests web/tests
CMD ["node", "web/tests/browser.cjs"]
