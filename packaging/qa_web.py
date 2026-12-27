"""Run with the Playwright Python runtime and installed Edge, using an in-memory CAD fixture."""
import argparse
import json
from pathlib import Path
import tempfile
import threading
from playwright.sync_api import sync_playwright, expect
from qa_studio import DemoHandler, fixture, server


def check(page, base, out, store):
    problems = []
    page.on("pageerror", lambda exc: problems.append(str(exc)))
    page.on("console", lambda msg: problems.append(msg.text) if msg.type == "error" else None)
    page.set_default_timeout(5000)

    def visit(path, width, height):
        page.set_viewport_size({"width":width, "height":height})
        page.goto(base+path)
        page.wait_for_load_state("networkidle")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), (path, width)
    def snap(name, selector=None):
        target = page.locator(selector) if selector else page
        if out:
            target.screenshot(path=out / (name+".png"), animations="disabled")
    q = page.locator
    visit("/?compact=1", 275, 692)
    name = "Избранное · Штампы"
    star = page.get_by_role("button", name=name, exact=True)
    star.focus()
    page.keyboard.press("Space")
    expect(q("#compact-favorites .command-star")).to_have_attribute("aria-pressed","true")
    expect(q("#compact-groups [data-key=CSTSHEETSTAMP]")).to_be_focused()
    q("#compact-search").fill("обмен")
    q("#compact-results [data-key='duct:balance']").click()
    expect(q("#compact-results .command-star").first).to_have_attribute("aria-pressed","true")
    page.reload(wait_until="networkidle")
    expect(q("#compact-favorites .command-star")).to_have_count(2)
    snap("palette")
    q("#compact-favorites .command-star").first.click()
    expect(q("#compact-favorites .command-star")).to_have_count(1)
    q("#compact-favorites .command-star").first.click()
    expect(q("#compact-favorites")).to_be_hidden()
    expect(q("#compact-search")).to_be_focused()
    print("Favorites: keyboard, search, restore, remove OK")
    stamp = "/?compact=1&dialog=1&view=frames&tab=stamp"
    for width,height in [(410,650), (705,650), (1120,830)]:
        visit(stamp,width,height)
        q("#hs-toggle").click()
        expect(q("#hs-all")).to_be_enabled()
        q("#hs-all").check()
        expect(q("#hs-skip")).to_be_checked()
        expect(q("#hs-columns input[value=name]")).to_be_checked()
        assert q("#hs-side").evaluate("e => e.scrollWidth <= e.clientWidth+1")
        q("#hs-apply").click()
        expect(q("#hs-review")).to_be_visible()
        expect(q("#hs-review table")).to_have_count(3)
        expect(q("#hs-warning")).to_be_hidden()
        assert q("#hs-review").evaluate("e=> e.scrollWidth <= e.clientWidth+1")
        if width==1120:
            snap("comparison")
        page.keyboard.press("Escape")
        expect(q("#hs-review")).to_be_hidden()
        q("#hs-columns input[value=date]").check()
        q("#hs-skip").uncheck()
        q("#hs-apply").click()
        expect(q("#hs-warning")).to_be_visible()
        expect(q("#hs-confirm")).to_be_disabled()
        q("#hs-allow-clear").check()
        expect(q("#hs-confirm")).to_be_enabled()
        q("#hs-back").click()
        expect(q("#hs-allow-clear")).to_be_hidden()
        if width==1120:
            q("#hs-skip").check()
            q("#hs-columns input[value=date]").uncheck()
            q("#hs-apply").click()
            q("#hs-confirm").click()
            expect(q("#hs-status")).to_contain_text("3 из 3")
            q("#hs-all").check()
            q("#hs-apply").click()
            expect(q("#hs-status")).to_contain_text("Нет изменений")
    print("Stamps: 3 widths, preview, clear confirmation, cancel, save, recheck OK")
    balance = "/utility?tool=balance"
    visit(balance,516,818)
    expect(q("#bal-area")).to_be_enabled()
    q("#bal-area").fill("42,5")
    q("#bal-rooms").fill("2")
    q("#bal-floors").fill("12")
    q("#bal-copy").click()
    q("#bal-area").fill("39")
    expect(q("#bal-state")).to_contain_text("Сохранено")
    expect(q("#bal-result")).to_be_visible()
    page.reload(wait_until="networkidle")
    expect(q("#bal-area")).to_have_value("39")
    expect(q("#bal-flat")).to_have_value("1")
    expect(q("#bal-floors")).to_have_value("12")
    expect(q("#bal-file")).to_have_text("Корпус 2. ОВ.dwg")
    q("#bal-flat").select_option("0")
    expect(q("#bal-area")).to_have_value("42,5")
    expect(q("#bal-result")).to_be_visible()
    snap("balance")
    q("#bal-restore summary").click()
    with page.expect_download() as downloading:
        q("#bal-backup").click()
    backup = downloading.value.path()
    assert json.loads(backup.read_text(encoding="utf-8"))["sets"]["custom"]["index"]==0
    q("#bal-area").fill("17")
    expect(q("#bal-state")).to_contain_text("Сохранено")
    q("#bal-load-file").set_input_files(backup)
    q("#bal-replace").click()
    expect(q("#bal-area")).to_have_value("42,5")
    expect(q("#bal-state")).to_contain_text("Сохранено")
    visit(balance,370,680)
    expect(q("#bal-rooms")).to_have_value("2")
    expect(q("#bal-area")).to_have_value("42,5")
    q("#bal-area").fill("")
    expect(q("#bal-state")).to_contain_text("Сохранено")
    page.reload(wait_until="networkidle")
    expect(q("#bal-area")).to_have_value("")
    print("Autosave: profile, selection, raw input, backup, import and reload OK")
    for lang in ("en","ar","de"):
        store.write("language",{"language":lang})
        visit("/?compact=1",230,600)
        assert page.evaluate("document.documentElement.lang")==lang
        expect(q("#compact-groups .command-star").first).to_have_attribute("aria-pressed","false")
        visit(balance,410,690)
        assert q("#vent-body").evaluate("e=>e.scrollWidth<=e.clientWidth+1"), lang
    print("Languages: en, ar, de OK")
    store.write("language",{"language":"ru"})
    assert not problems, problems[:5]
    visit(balance,516,818)
    other = page.context.new_page()
    conflicts = []
    def conflict_response(response):
        if response.status == 409:
            conflicts.append(response.url)
    page.on("response", conflict_response)
    try:
        other.goto(base+balance,wait_until="networkidle")
        other.fill("#bal-area","23")
        expect(other.locator("#bal-state")).to_contain_text("Сохранено")
        q("#bal-area").fill("60")
        expect(q("#bal-state")).to_contain_text("другом окне")
        q("#bal-open").click()
        expect(q("#bal-open")).to_have_text("Заменить мои правки")
        q("#bal-open").click()
        expect(q("#bal-area")).to_have_value("23")
        other.fill("#bal-area","30")
        expect(other.locator("#bal-state")).to_contain_text("Сохранено")
        q("#bal-area").fill("45")
        expect(q("#bal-drop")).to_be_visible()
        q("#bal-drop").click()
        expect(q("#vent-panel")).to_be_visible()
        q("#bal-drop").click()
        expect(q("#vent-panel")).to_be_hidden()
        page.reload(wait_until="networkidle")
        expect(q("#bal-area")).to_have_value("30")
    finally:
        other.close()
        page.remove_listener("response", conflict_response)
    assert conflicts == [base + "/api/ventilation/balance-save"] * 2, conflicts
    assert len(problems) == 2 and all("409" in message for message in problems), problems
    problems.clear()
    print("Two windows: stale writer rejected, explicit reload/discard OK")

    store.write("language",{"language":"ru"})
    issue = "/?compact=1&dialog=1&view=release"
    for width,height in [(303,590),(995,675)]:
        visit(issue,width,height)
        expect(q("#rel-rows tr")).to_have_count(3)
        assert q("#release-dialog").evaluate("e=> e.scrollWidth<=e.clientWidth+1")
        if width>700:
            snap("release","#release-dialog")
        q("#rel-problems").check()
        expect(q("#rel-rows tr")).to_have_count(1)
        expect(q("#rel-count")).to_contain_text("1 / 1")
        q("#rel-problems").uncheck()
        q("#rel-all").uncheck()
        expect(q("#rel-create")).to_be_disabled()
        q("#rel-all").check()
        q("[data-mode=register]").click()
        q("#rel-plan").click()
        expect(q("#rel-diff tbody tr")).to_have_count(3)
        q("#rel-back").click()
    import sheet_excel
    import base64
    q("[data-mode=excel]").click()
    with page.expect_download() as downloading:
        q("#rel-export").click()
    exported = downloading.value.path().read_bytes()
    rows = sheet_excel.read(base64.b64encode(exported).decode())
    rows[0]["title"]="Общие данные. Изменение 1"
    rows[1]["total"]="3"
    file = sheet_excel.workbook(sheet_excel.COLS,[(row,[]) for row in reversed(rows)])
    q("#rel-file-picker").set_input_files({"name":"import.xlsx","mimeType":"application/octet-stream","buffer":file})
    expect(q("#rel-diff tbody tr")).to_have_count(2)
    snap("excel-review","#release-dialog")
    q("#rel-apply").click()
    expect(q("#rel-rows button").first).to_have_text("Общие данные. Изменение 1")
    q("[data-mode=print]").click()
    q("#rel-create").click()
    with page.expect_download(timeout=6000) as downloading:
        q("#rel-apply").click()
    from pypdf import PdfReader
    assert len(PdfReader(downloading.value.path()).pages)==3
    q("#rel-accept").click()
    expect(q("#rel-result")).to_contain_text("Выпущено листов 3")
    q("#rel-changed").check()
    q("#rel-create").click()
    q("#rel-apply").click()
    expect(q("#rel-result")).to_contain_text("изменений нет")
    print("Release UI: 303/995, review, XLSX round trip, PDF receipt and unchanged pages OK")
    for language in ("en","ar","de"):
        store.write("language",{"language":language})
        visit(issue,360,660)
        expect(q("#rel-rows tr")).to_have_count(3)
        assert q("#rel-title").inner_text() != "Выпуск комплекта"
        assert q("#release-dialog").evaluate("e=> e.scrollWidth<=e.clientWidth+1"), language
        assert q("#rel-rows button").first.inner_text() == "Общие данные. Изменение 1"
    store.write("language",{"language":"ru"})
    print("Release localization, protected DWG text and RTL OK")
    assert not problems, problems[:3]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path)
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, server.LocalApp(("127.0.0.1",0),DemoHandler) as http:
        test = fixture(http,Path(tmp))
        worker = threading.Thread(target=http.serve_forever,args=(.05,),daemon=True)
        worker.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(channel="msedge",headless=True)
                try:
                    page=browser.new_context().new_page()
                    check(page,http.app.origin,args.out,http.app.storage)
                finally:
                    browser.close()
        finally:
            http.shutdown()
            worker.join(2)
            test.doCleanups()


if __name__=="__main__":
    main()
