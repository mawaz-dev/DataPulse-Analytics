"""Run the actual PHP dashboard with Chromium, verify interactions and capture media."""
import argparse
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from datapulse.analytics import Filters, report
from datapulse.database import import_dataset
from datapulse.dataset import export_dataset


def dollars(cents):
    return f"${cents/100:,.2f}"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="artifacts/dashboard-walkthrough")
    p.add_argument("--chromium")
    a = p.parse_args()
    out = Path(a.output)
    out.mkdir(parents=True, exist_ok=False)
    fixture = out.parent / (out.name + "-fixture")
    export_dataset(fixture, seed=2026, rows=1200)
    db = fixture / "retail.sqlite"
    import_dataset(fixture, db)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    process = subprocess.Popen([sys.executable, "scripts/serve.py", str(db), "--port", str(port)])
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("Dashboard exited before HTTP startup")
            try:
                with urlopen(url+"/api/health", timeout=0.4) as r:
                    if r.status == 200:
                        break
            except OSError:
                time.sleep(.05)
        else:
            raise RuntimeError("Dashboard did not start")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=a.chromium)
            context = browser.new_context(viewport={"width":1360,"height":940}, record_video_dir=out)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(url)
            expect(page.locator("#status")).to_contain_text("Verified dataset")
            base = report(db)
            expect(page.locator("#revenue")).to_have_text(dollars(base["kpis"]["net_revenue_cents"]))
            expect(page.locator("#monthly tr")).to_have_count(24)
            expect(page.locator("#categories .category-row")).to_have_count(3)
            expect(page.locator("#chart")).to_be_visible()
            page.screenshot(path=out/"overview.jpg", type="jpeg", quality=75)
            page.wait_for_timeout(1500)
            page.locator("[name=start]").fill("2025-01-01")
            page.locator("[name=category]").select_option("Home")
            page.locator("[name=channel]").select_option("online")
            page.locator("#apply").click()
            filtered = report(db, Filters(start="2025-01-01", category="Home", channel="online"))
            expect(page.locator("#revenue")).to_have_text(dollars(filtered["kpis"]["net_revenue_cents"]))
            expect(page.locator("#monthly tr")).to_have_count(12)
            expect(page.locator("#categories .category-row")).to_have_count(1)
            page.screenshot(path=out/"filtered.jpg", type="jpeg", quality=75)
            page.wait_for_timeout(1500)
            page.locator("#reset").click()
            expect(page.locator("#revenue")).to_have_text(dollars(base["kpis"]["net_revenue_cents"]))
            expect(page.locator("#monthly tr")).to_have_count(24)
            page.locator("#dimension").select_option("channel")
            expect(page.locator("#categories .category-row")).to_have_count(2)
            page.get_by_role("button", name="Filter channel to online").click()
            online = report(db, Filters(channel="online"))
            expect(page.locator("#revenue")).to_have_text(dollars(online["kpis"]["net_revenue_cents"]))
            with page.expect_download() as event:
                page.locator("#export").click()
            downloaded = event.value
            import csv
            actual = list(csv.DictReader(downloaded.path().read_text().splitlines()))
            expected = [{k: "" if v is None else str(v) for k,v in row.items()} for row in online["monthly"]]
            assert actual == expected
            page.screenshot(path=out/"drilldown.jpg", type="jpeg", quality=75)
            page.wait_for_timeout(1300)
            # The research page has its own full-period audited startup snapshot.
            from datapulse.reporting import snapshot
            evidence = snapshot(db)
            page.get_by_role("link", name="Forecast & anomalies").click()
            expect(page.locator("#status")).to_have_text("Verified startup snapshot")
            expect(page.locator("#predictions tr")).to_have_count(3)
            expect(page.locator("#predictions tr").first.locator("td").last).to_have_text(dollars(evidence["forecast"]["predictions"][0]["last_value"]))
            page.locator("#model").select_option("linear_trend")
            expect(page.locator("#predictions tr").first.locator("td").last).to_have_text(dollars(evidence["forecast"]["predictions"][0]["linear_trend"]))
            page.locator("#step").select_option("2")
            expect(page.locator("#evaluation tr").first.locator("td").nth(2)).to_have_text(dollars(evidence["backtest"]["metrics"]["last_value"]["by_step"][1]["mae_cents"]))
            page.locator("#anomaly-filter").select_option("flagged")
            flags = evidence["anomalies"]["counts"]["high"] + evidence["anomalies"]["counts"]["low"]
            expect(page.locator("#anomaly-count")).to_have_text(f"{flags} of 24 months")
            expect(page.locator('#anomaly-rows tr[data-status]')).to_have_count(flags)
            page.screenshot(path=out/"research.jpg", type="jpeg", quality=80)
            page.wait_for_timeout(1500)
            page.locator("#anomaly-filter").select_option("all")
            page.locator("#anomaly-title").scroll_into_view_if_needed()
            page.screenshot(path=out/"research-anomalies.jpg", type="jpeg", quality=80)
            page.wait_for_timeout(1200)
            # Actual browser downloads must replay against the source warehouse.
            from datapulse.reporting import verify_bundle
            bundle_dir = out / "downloaded-bundle"
            bundle_dir.mkdir()
            for label, filename in (("Download snapshot", "snapshot.json"), ("Download manifest", "manifest.json")):
                with page.expect_download() as event:
                    page.get_by_role("link", name=label).click()
                artifact = event.value
                assert artifact.suggested_filename == filename
                artifact.save_as(bundle_dir / filename)
            assert verify_bundle(db, bundle_dir)["verified"]
            page.screenshot(path=out/"research-export.jpg", type="jpeg", quality=80)
            assert not errors, errors
            video = page.video
            context.close()
            video.save_as(out/"walkthrough.webm")
            video.delete()
            mobile = browser.new_page(viewport={"width":390,"height":844}, device_scale_factor=1, is_mobile=True, has_touch=True)
            mobile.goto(url)
            expect(mobile.locator("#status")).to_contain_text("Verified dataset")
            expect(mobile.locator("#revenue")).to_have_text(dollars(base["kpis"]["net_revenue_cents"]))
            assert mobile.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            mobile.screenshot(path=out/"mobile.jpg", type="jpeg", quality=75, full_page=True)
            mobile.get_by_role("link", name="Forecast & anomalies").click()
            expect(mobile.locator("#status")).to_have_text("Verified startup snapshot")
            assert mobile.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            mobile.screenshot(path=out/"research-mobile.jpg", type="jpeg", quality=75, full_page=True)
            browser.close()
    finally:
        process.terminate()
        process.wait(timeout=10)


if __name__ == "__main__":
    main()
