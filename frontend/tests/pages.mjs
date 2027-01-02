// Opens every page with every role, on a computer and on a phone, in the two looks that are not only colors, and then the
// main ones in each look, light and dark.
// It fails if a page has an error, asks for something that does not answer, is wider than the screen, or has a text
// that is hard to read. The app has to be running with the demo data.   node tests/pages.mjs [address] [folder for pictures]
import { mkdirSync } from 'node:fs'
import { createRequire } from 'node:module'
import { chromium } from 'playwright'

const [address = 'http://localhost:8000', pictures] = process.argv.slice(2)
const AXE = createRequire(import.meta.url).resolve('axe-core/axe.min.js')
const RULES = ['color-contrast', 'button-name', 'link-name', 'label', 'image-alt']
const COMPUTER = { width: 1280, height: 800 }, PHONE = { width: 390, height: 844 }
const STAFF = ['/', '/clases', '/maquinas', '/tareas', '/notificaciones', '/mi-cuenta', '/ayuda']
const PAGES = {
  gerencia: [...STAFF, '/ingreso', '/socios', '/socios/1', '/pagos', '/clases/20', '/planificaciones', '/stock', '/maquinas/1', '/personal', '/novedades', '/informes', '/mensajes', '/usuarios', '/auditoria'],
  encargado: ['/', '/personal', '/stock', '/novedades'],
  secretaria: ['/', '/socios', '/stock', '/mensajes'],
  asesor: ['/', '/ingreso', '/maquinas'],
  profesora: ['/', '/clases', '/planificaciones'],
  mantenimiento: ['/', '/maquinas', '/maquinas/1'],
  socio: ['/', '/pagar', '/plan', '/cronograma', '/asistencia', '/salud', '/notificaciones', '/mi-cuenta', '/ayuda'],
}
const LOOKS = ['hexacode', 'petroleo', 'hierro', 'tiza', 'tarima', 'goma', 'bronce']
const ENTRANCE = ['/', '/?entrar']  // the cover and the form
const MAIN = { gerencia: ['/', '/clases', '/socios/1', '/mi-cuenta'], secretaria: ['/stock', '/tareas'], socio: ['/', '/pagar'] }

if (pictures) mkdirSync(pictures, { recursive: true })
const browser = await chromium.launch()
const problems = new Set(), tokens = {}
let opened = 0

for (const username of Object.keys(PAGES)) {
  const answer = await fetch(`${address}/api/auth/token`, { method: 'POST', body: new URLSearchParams({ username, password: 'squatgym' }) })
  tokens[username] = (await answer.json()).access_token
}

async function visit(user, routes, viewport, colorScheme, look) {
  const context = await browser.newContext({ viewport, colorScheme, locale: 'es-AR', reducedMotion: 'reduce' })
  await context.addInitScript(([token, chosen]) => {
    if (token) localStorage.setItem('squatgym.token', token)
    localStorage.setItem('squatgym.look', chosen)
  }, [tokens[user], look])
  const page = await context.newPage()
  let route = ''
  const report = (what) => problems.add(`${user ?? 'sin sesión'} ${route} (${viewport.width} px, ${look}, ${colorScheme}): ${what}`)
  page.on('pageerror', (error) => report(error.message))
  page.on('console', (message) => message.type() === 'error' && report(message.text()))
  page.on('response', (response) => response.status() >= 400 && report(`${response.status()} ${response.url()}`))
  for (route of routes) {
    await page.goto(address + route, { waitUntil: 'networkidle' })
    const { wider, empty } = await page.evaluate(() => ({
      wider: document.documentElement.scrollWidth - innerWidth, empty: (document.querySelector('main') ?? document.body).innerText.length < 40 }))
    if (wider > 1) report(`es ${wider} px más ancha que la pantalla`)
    if (empty) report('está vacía')
    await page.addScriptTag({ path: AXE })
    const faults = await page.evaluate(async (rules) => (await globalThis.axe.run(document, { runOnly: rules })).violations
      .flatMap((v) => v.nodes.map((n) => `${v.id} ${n.any[0]?.data?.contrastRatio ?? ''} en ${n.html.slice(0, 110)}`)), RULES)
    faults.forEach(report)
    if (pictures) await page.screenshot({ path: `${pictures}/${look}-${colorScheme}-${viewport.width}-${user ?? 'entrada'}${route.replace(/\W+/g, '_')}.png` })
    opened += 1
  }
  await context.close()
}

const visits = [
  ...['petroleo', 'hexacode'].flatMap((look) => Object.entries(PAGES).flatMap(([user, routes]) => [[user, routes, COMPUTER, 'light', look], [user, routes, PHONE, 'dark', look]])),
  [undefined, ENTRANCE, PHONE, 'light', 'hexacode'],
  ...LOOKS.flatMap((look) => ['light', 'dark'].flatMap((scheme) => [
    [undefined, ENTRANCE, COMPUTER, scheme, look], ...Object.entries(MAIN).map(([user, routes]) => [user, routes, user === 'socio' ? PHONE : COMPUTER, scheme, look])])),
]
await Promise.all(Array.from({ length: 6 }, async () => { while (visits.length) await visit(...visits.shift()) }))
await browser.close()
problems.forEach((problem) => console.log(problem))
console.log(problems.size ? `${problems.size} problemas en ${opened} pantallas` : `${opened} pantallas, sin problemas`)
process.exit(problems.size ? 1 : 0)
