// Builds editor.html: the editor page with the house builder, the sample house and the game code inside.
const fs = require('fs');
const path = require('path');
const root = path.join(__dirname, '..');
let html = fs.readFileSync(path.join(root, 'editor/editor.src.html'), 'utf8');
const houseJs = fs.readFileSync(path.join(root, 'tools/house.js'), 'utf8');
const layout = JSON.stringify(JSON.parse(fs.readFileSync(path.join(root, 'layouts/default.json'), 'utf8'))).replace(/</g, '\\u003c');
const rom = fs.readFileSync(path.join(root, 'build/code.gba')).toString('base64');
html = html.replace('/*__HOUSE_JS__*/', () => houseJs.replace(/<\/script/gi, '<\\/script'))
  .replace('"__BASE_ROM__"', () => JSON.stringify(rom))
  .replace('/*__DEFAULT_LAYOUT__*/null', () => layout);
fs.writeFileSync(path.join(root, 'editor.html'), html);
console.log('editor.html: %d KB', Math.round(html.length / 1024));
