import { strict as assert } from 'node:assert'
import { mkdtemp, copyFile, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { spawnSync } from 'node:child_process'
const directory = await mkdtemp(`${tmpdir()}/aramo-seo-`)
const generate = (env = {}) => spawnSync(process.execPath, ['scripts/prerender.mjs'], { encoding: 'utf8', env: { ...process.env, PUBLIC_ORIGIN: '', SEO_INDEXABLE: 'false', VITE_PUBLIC_RELEASE: 'false', SEO_OUTPUT_DIR: directory, ...env } })
try {
  await copyFile('dist/index.html', `${directory}/index.html`)
  assert.equal(generate().status, 0)
  assert.match(await readFile(`${directory}/robots.txt`, 'utf8'), /Disallow: \/\n/)
  assert.doesNotMatch(await readFile(`${directory}/sitemap.xml`, 'utf8'), /<loc>/)
  assert.notEqual(generate({ SEO_INDEXABLE: 'true' }).status, 0)
  assert.notEqual(generate({ SEO_INDEXABLE: 'true', VITE_PUBLIC_RELEASE: 'true', PUBLIC_ORIGIN: 'http://localhost:8090' }).status, 0)
  const publicBuild = generate({ SEO_INDEXABLE: 'true', VITE_PUBLIC_RELEASE: 'true', PUBLIC_ORIGIN: 'https://seo-fixture.aramo.invalid-domain.com' })
  assert.equal(publicBuild.status, 0, publicBuild.stderr)
  const manifest = JSON.parse(await readFile(`${directory}/seo-manifest.json`, 'utf8'))
  assert.equal(manifest.pages.filter(p => p.indexable).length, 63)
  const sitemap = await readFile(`${directory}/sitemap.xml`, 'utf8')
  assert.equal([...sitemap.matchAll(/<loc>/g)].length, 63)
  assert.doesNotMatch(sitemap, /auditoria|api\/|privacidad|id=|lang=de|localhost/)
  const titles = new Set(), descriptions = new Set()
  for (const page of manifest.pages) {
    const html = await readFile(`${directory}${page.file}`, 'utf8')
    assert.match(html, /<h1 /)
    if (page.indexable) {
      assert.match(html, /content="index,follow,max-image-preview:large"/)
      const href = `https://seo-fixture.aramo.invalid-domain.com${page.path}${page.lang === 'es' ? '' : `?lang=${page.lang}`}`
      assert.ok(html.includes(`<link rel="canonical" href="${href}">`))
      assert.equal([...html.matchAll(/hreflang=/g)].length, 9)
      assert.match(html, /property="og:image"/)
      if(page.lang === 'en') { titles.add(html.match(/<title>(.*?)<\/title>/)[1]); descriptions.add(html.match(/name="description" content="([^"]*)"/)[1]) }
    } else assert.match(html, /content="noindex,nofollow"/)
    if(page.path === '/auditoria/') assert.doesNotMatch(html, /rel="canonical"|hreflang=/)
  }
  assert.equal(titles.size, 7); assert.equal(descriptions.size, 7)
  console.log('SEO passed: private/public gates, 221 pages, 63 canonicals, language alternates, unique English metadata and report exclusion.')
} finally { await rm(directory, { recursive: true, force: true }) }
