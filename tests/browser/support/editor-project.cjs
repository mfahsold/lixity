// Create a suite-local manuscript and start the real editor HTTP routes.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {startPythonServer} = require('./native-server.cjs');

async function startEditorProject(text, {prefix, keepArtifacts = false, language = 'en'}) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), prefix));
  const source = path.join(root, 'book.md');
  const removeProject = () => fs.rmSync(root, {recursive: true, force: true});
  try {
    fs.writeFileSync(source, text);
    const server = await startPythonServer([path.join(__dirname, '..', 'editor-server.py'), root, language]);
    return {
      root,
      source,
      base: server.fixture.base,
      async close() {
        try {
          await server.close();
        } finally {
          if (!keepArtifacts) removeProject();
        }
      },
    };
  } catch (error) {
    removeProject();
    throw error;
  }
}

module.exports = {startEditorProject};
