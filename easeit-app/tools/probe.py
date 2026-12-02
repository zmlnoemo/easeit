import asyncio, sys
from playwright.async_api import async_playwright
DIST="/Users/zml/aiwork/easeit/easeit-app/dist"
BASE="http://127.0.0.1:5180"
async def main():
    import mimetypes, os
    from pathlib import Path
    async with async_playwright() as p:
        b=await p.chromium.launch()
        ctx=await b.new_context(viewport={"width":393,"height":852})
        pg=await ctx.new_page()
        async def handler(route):
            u=route.request.url
            path=u.replace(BASE,"")
            f=Path(DIST)/path.lstrip("/")
            if path.startswith("/api"):
                return await route.fulfill(status=503,body="{}")
            if f.is_dir(): f=f/"index.html"
            if not f.exists():
                f=Path(DIST)/"index.html"
            ct=mimetypes.guess_type(str(f))[0] or "application/octet-stream"
            await route.fulfill(status=200, body=f.read_bytes(), headers={"Content-Type":ct})
        await pg.route("**/*", handler)
        for route in sys.argv[1:]:
            await pg.goto(BASE+route)
            await pg.wait_for_timeout(700)
            print("==",route)
            els=await pg.evaluate("""()=>{const out=[];document.querySelectorAll('*').forEach(e=>{const r=e.getBoundingClientRect();if(r.height>4&&r.width>4&&e.children.length===0){const t=(e.textContent||'').trim().slice(0,24);if(t)out.push([t,Math.round(r.top),Math.round(r.left),Math.round(r.width),Math.round(r.height)])}});return out}""")
            for e in els: print("   ",e)
        await b.close()
asyncio.run(main())
