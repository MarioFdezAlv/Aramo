import { readFile, readdir } from 'node:fs/promises'
import assert from 'node:assert/strict'
import ts from 'typescript'
const directory = new URL('../src/locales/', import.meta.url)
const base = JSON.parse(await readFile(new URL('es.json', directory), 'utf8'))
const names = (await readdir(directory)).filter(n => n.endsWith('.json'))
const registry = await readFile(new URL('../src/i18n.ts', import.meta.url), 'utf8')
const expected = [...registry.matchAll(/code: '([^']+)'/g)].map(m => `${m[1]}.json`)
assert.deepEqual(names.sort(), expected.sort(), 'Language registry and catalog files must match')
for (const name of names) {
  const data = JSON.parse(await readFile(new URL(name, directory), 'utf8'))
  assert.deepEqual(Object.keys(data).sort(), Object.keys(base).sort(), `${name}: missing or extra keys`)
  for (const [key, value] of Object.entries(data)) {
    assert.equal(typeof value, 'string', `${name}: ${key}`)
    assert(value.trim(), `${name}: empty translation for ${key}`)
  }
}
const invariant = new Set(['Aramo', 'DNS', 'SPF', 'DKIM', 'DMARC', 'SSL / TLS', 'tudominio.es', 'tu@dominio.es'])
for (const file of (await readdir(new URL('../src/', import.meta.url))).filter(name => name.endsWith('.tsx'))) {
  const code = await readFile(new URL(`../src/${file}`, import.meta.url), 'utf8')
  const source = ts.createSourceFile(file, code, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX)
  function visit(node) {
    if (ts.isCallExpression(node) && node.expression.getText(source) === 't' && node.arguments[0] && ts.isStringLiteral(node.arguments[0])) {
      const value = node.arguments[0].text
      assert(value in base || invariant.has(value), `Uncatalogued UI message: ${value}`)
    }
    ts.forEachChild(node, visit)
  }
  visit(source)
}
console.log(`${names.length} locales × ${Object.keys(base).length} messages: complete; UI keys verified.`)

const serviceCopy = JSON.parse(await readFile(new URL('../src/service-copy.json', import.meta.url), 'utf8'))
for (const value of Object.values(serviceCopy).flat()) {
  assert(value in base, `Uncatalogued service message: ${value}`)
  for (const name of names) {
    const data = JSON.parse(await readFile(new URL(name, directory), 'utf8'))
    assert(data[value]?.trim(), `${name}: missing service text ${value}`)
  }
}
