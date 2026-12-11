// Luồng ghi chuỗi thật qua giao diện: React -> POST /api/operations -> ví (mock) ký -> submit -> theo dõi tới SUCCEEDED.
// Chạy tuần tự: công bố một dòng mẫu, xác minh đúng cảnh báo đó, cấp NFT, chuyển NFT, cấp/thu hồi role.
import { expect, test, type Page } from "@playwright/test";
import { getAddress } from "viem";

const ADMIN = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266";

async function login(page: Page, path: string, role: string) {
  const sep = path.includes("?") ? "&" : "?";
  await page.goto(`${path}${sep}mock=${role}`);
  await page.getByTestId("connect").click();
  await page.getByTestId("wallet").click();
  await page.getByTestId("login").click();
  await expect(page.getByTestId("signed-in")).toBeVisible();
  await page.locator("h1").click(); // đóng menu ví
}

/** Đi hết hộp thoại: (Tiếp tục) -> xem trước -> Ký -> chờ thành công. */
async function runDialog(page: Page, shot?: string) {
  const dlg = page.getByTestId("op-dialog");
  await expect(dlg).toBeVisible();
  if (await page.getByTestId("op-prepare").isVisible()) await page.getByTestId("op-prepare").click();
  await expect(page.getByTestId("op-preview")).toBeVisible();
  if (shot) await page.screenshot({ path: `test-results/screens/${shot}-xem-truoc.png` });
  await page.getByTestId("op-sign").click();
  await expect(page.getByTestId("op-success")).toBeVisible({ timeout: 30_000 });
  if (shot) await page.screenshot({ path: `test-results/screens/${shot}-thanh-cong.png` });
  await page.getByTestId("op-close").click();
  await expect(dlg).toBeHidden();
}

test.describe.serial("thao tác ghi chuỗi", () => {
  let alertId = 0;

  test("PUBLISHER công bố một dòng mẫu chưa công bố", async ({ page, request }) => {
    await login(page, "/alerts?tab=samples", "publisher");
    const btn = page.locator('button[data-testid^="publish-"]').first();
    await expect(page.getByTestId("samples-table")).toBeVisible();
    test.skip(await btn.count() === 0, "Chuỗi đã công bố hết 14 dòng mẫu: bật lại Hardhat node + deploy:local để chạy lại");
    const localId = Number((await btn.getAttribute("data-testid"))!.split("-")[1]);
    await btn.click();
    // Không còn ô nhập CID: hộp thoại tự tạo gói bằng chứng (mã hoá + ghim IPFS) rồi mới dựng giao dịch (§F.3)
    await expect(page.getByTestId("field-cid")).toHaveCount(0);
    await expect(page.getByTestId("bundle-note")).toContainText("audit_report.pdf", { timeout: 30_000 });
    const cid = (await page.getByTestId("bundle-note").innerText()).match(/Mã gói \(CID\): (\S+)/)![1];
    await expect(page.getByTestId("op-preview")).toContainText(cid);          // giao dịch dùng đúng CID của gói
    await runDialog(page, "7-cong-bo");
    const sample = (await (await request.get("/api/samples")).json()).find((s: any) => s.localId === localId);
    expect(sample.alertId).toBeGreaterThan(0);
    alertId = sample.alertId;
    await expect(page.locator(`[data-testid="publish-${localId}"]`)).toHaveCount(0); // nút biến mất sau khi công bố
  });

  test("VERIFIER xác minh đúng cảnh báo vừa công bố", async ({ page, request }) => {
    test.skip(!alertId, "Bước công bố bị bỏ qua");
    await login(page, "/alerts", "verifier");
    await page.getByTestId(`attest-${alertId}`).click();
    await expect(page.getByTestId("op-preview")).toContainText("Kết quả contract sẽ chấm");
    await runDialog(page, "8-xac-minh");
    const a = await (await request.get(`/api/alerts/${alertId}`)).json();
    expect(["ConfirmedDepeg", "NoDepeg"]).toContain(a.outcome);
    await expect(page.getByTestId(`attest-${alertId}`)).toHaveCount(0);
  });

  const openEvidence = async (page: Page) => {
    await page.getByTestId("alert-row").filter({ hasText: `#${alertId}` }).first().click();
    await expect(page.getByTestId("evidence-ok")).toBeVisible({ timeout: 30_000 });
  };
  const fileUrl = () => `/api/alerts/${alertId}/evidence/files/audit_report.pdf`;

  test("Bằng chứng: VERIFIER mở được PDF gốc (§F.6, E2E-6)", async ({ page }) => {
    test.skip(!alertId, "Bước công bố bị bỏ qua");
    await login(page, "/alerts", "verifier");
    await openEvidence(page);
    // Bấm nút: backend giải mã, trang tạo tệp (blob) đúng kiểu PDF rồi mở ở tab mới, không lộ JSON lỗi.
    // Ghi lại blob trang tạo ra: Chromium chạy ngầm không có trình xem PDF nên không kiểm bằng địa chỉ tab được.
    await page.evaluate(() => {
      const w = window as unknown as { __blobs: { type: string; size: number }[] };
      w.__blobs = [];
      const orig = URL.createObjectURL.bind(URL);
      URL.createObjectURL = (b: Blob | MediaSource) => {
        if (b instanceof Blob) w.__blobs.push({ type: b.type, size: b.size });
        return orig(b);
      };
    });
    const [resp, tab] = await Promise.all([
      page.waitForResponse((r) => r.url().endsWith(fileUrl())),
      page.context().waitForEvent("page"),
      page.getByTestId("evidence-open-audit_report.pdf").click(),
    ]);
    expect(resp.status()).toBe(200);
    const blobs = await page.evaluate(() => (window as unknown as { __blobs: { type: string; size: number }[] }).__blobs);
    expect(blobs).toHaveLength(1);
    expect(blobs[0].type).toContain("application/pdf");
    expect(blobs[0].size).toBeGreaterThan(1000);
    expect(tab.isClosed()).toBe(false);                                         // thành công thì tab giữ lại
    await tab.close();
    await expect(page.getByTestId("evidence-open-error-audit_report.pdf")).toHaveCount(0);
    const pdf = await page.request.get(fileUrl());                             // cùng cookie phiên của trang
    expect(pdf.status()).toBe(200);
    expect(pdf.headers()["content-type"]).toContain("application/pdf");
    expect(pdf.headers()["cache-control"]).toBe("no-store");
    expect((await pdf.body()).subarray(0, 4).toString()).toBe("%PDF");
    await page.getByTestId("evidence-panel").scrollIntoViewIfNeeded();
    await page.screenshot({ path: "test-results/screens/8b-bang-chung-verifier.png" });
  });

  test("Bằng chứng: VERIFIER vừa bị thu hồi role bấm mở thì thấy câu dễ hiểu, không phải JSON thô", async ({ page }) => {
    test.skip(!alertId, "Bước công bố bị bỏ qua");
    await login(page, "/alerts", "verifier");
    await openEvidence(page);
    // Giả lập role bị thu hồi on-chain giữa phiên: backend trả 403 như thật
    await page.route(`**${fileUrl()}`, (route) => route.fulfill({
      status: 403, contentType: "application/json", body: JSON.stringify({ detail: "Ví 0x… không có quyền VERIFIER_ROLE" }),
    }));
    const pagesBefore = page.context().pages().length;
    await page.getByTestId("evidence-open-audit_report.pdf").click();
    const err = page.getByTestId("evidence-open-error-audit_report.pdf");
    await expect(err).toContainText("không còn giữ VERIFIER");
    await expect(err).not.toContainText("detail");
    await expect.poll(() => page.context().pages().length).toBe(pagesBefore);   // tab trống đã được đóng
    await page.getByTestId("evidence-panel").scrollIntoViewIfNeeded();
    await page.screenshot({ path: "test-results/screens/8d-bang-chung-mat-quyen.png" });
  });

  test("Bằng chứng: ví không giữ VERIFIER chỉ thấy manifest, mở tệp bị 403 (E2E-7)", async ({ page, request }) => {
    test.skip(!alertId, "Bước công bố bị bỏ qua");
    await login(page, "/alerts", "publisher");
    await openEvidence(page);
    await expect(page.getByTestId("evidence-open-audit_report.pdf")).toHaveCount(0);
    await expect(page.getByTestId("evidence-panel")).toContainText("Chỉ VERIFIER mở được bản gốc");
    await page.getByTestId("evidence-panel").scrollIntoViewIfNeeded();
    await page.screenshot({ path: "test-results/screens/8c-bang-chung-vi-khac.png" });
    expect((await page.request.get(fileUrl())).status()).toBe(403);
    expect((await request.get(fileUrl())).status()).toBe(401);                 // không đăng nhập
  });

  test("MINTER cấp NFT cho cảnh báo ConfirmedDepeg chưa có NFT", async ({ page, request }) => {
    await login(page, "/nft", "minter");
    const btn = page.locator('button[data-testid^="mint-"]').first();
    await expect(page.getByTestId("mint-queue")).toBeVisible();
    test.skip(await btn.count() === 0, "Không còn cảnh báo ConfirmedDepeg nào chưa có NFT");
    const id = Number((await btn.getAttribute("data-testid"))!.split("-")[1]);
    await btn.click();
    await runDialog(page, "9-cap-nft");
    const a = await (await request.get(`/api/alerts/${id}`)).json();
    expect(a.certificateTokenId).toBeGreaterThan(0);
    const card = page.getByTestId(`nft-${a.certificateTokenId}`);
    await expect(card.getByTestId("nft-verified")).toHaveText("Đã xác thực");
    await page.screenshot({ path: "test-results/screens/10-trang-nft.png", fullPage: true });
  });

  test("Chủ NFT (publisher) chuyển NFT sang ví khác", async ({ page, request }) => {
    await login(page, "/nft", "publisher");
    const btn = page.locator('button[data-testid^="transfer-"]').first();
    await expect(page.getByTestId("nft-grid")).toBeVisible();
    test.skip(await btn.count() === 0, "Publisher không còn giữ NFT nào");
    const tokenId = Number((await btn.getAttribute("data-testid"))!.split("-")[1]);
    await btn.click();
    await page.getByTestId("field-to").fill(ADMIN.toLowerCase());
    await runDialog(page);
    const c = await (await request.get(`/api/certificates/${tokenId}`)).json();
    expect(c.owner).toBe(ADMIN);
    expect(c.transferred).toBe(true);
  });

  test("ADMIN cấp rồi thu hồi VERIFIER cho một ví mới", async ({ page, request }) => {
    const addr = getAddress(`0x${[...crypto.getRandomValues(new Uint8Array(20))].map((b) => b.toString(16).padStart(2, "0")).join("")}`);
    await login(page, "/roles", "admin");
    await page.getByTestId("grant-registry").click();
    await page.getByTestId("field-role").selectOption("VERIFIER_ROLE");
    await page.getByTestId("field-account").fill(addr);
    await runDialog(page, "11-cap-role");
    await expect(page.getByTestId("members-VERIFIER")).toContainText(addr.slice(0, 6));
    await page.getByTestId(`revoke-${addr}`).click();
    await runDialog(page);
    await expect(page.getByTestId("members-VERIFIER")).not.toContainText(addr.slice(0, 6));
    const lookup = await (await request.get(`/api/roles/${addr}`)).json();
    expect(lookup.roles.VERIFIER).toBe(false);
  });

  test("Huỷ ở bước xem trước: operation thành CANCELLED, hiện trong Giao dịch của tôi", async ({ page }) => {
    await login(page, "/roles", "admin");
    await page.getByTestId("grant-registry").click();
    await page.getByTestId("field-account").fill(getAddress(`0x${"ab".repeat(20)}`));
    await page.getByTestId("op-prepare").click();
    await expect(page.getByTestId("op-preview")).toBeVisible();
    await page.getByRole("button", { name: "Huỷ" }).click();
    await page.getByTestId("nav-me").click();
    const rows = page.getByTestId("my-op-row");
    await expect(rows.first()).toContainText("Đã huỷ");
    await expect(page.getByTestId("my-ops")).toContainText("Thành công");
    // Mỗi lần bấm chỉ dựng MỘT giao dịch: không có thao tác nào kẹt ở "Chờ ký" (lỗi hộp thoại bị tạo lại)
    await expect(page.getByTestId("my-ops")).not.toContainText("Chờ ký");
    await page.screenshot({ path: "test-results/screens/12-giao-dich-cua-toi.png", fullPage: true });
  });

  test("Ví không có role: đăng nhập được nhưng không thấy nút thao tác nào", async ({ page }) => {
    await login(page, "/alerts", "viewer");
    await expect(page.getByTestId("my-roles")).toHaveCount(0); // menu đã đóng
    await expect(page.locator("th", { hasText: "Thao tác" })).toHaveCount(0);
    await page.getByTestId("tab-samples").click();
    await expect(page.locator('button[data-testid^="publish-"]')).toHaveCount(0);
    await page.goto("/nft?mock=viewer");
    await expect(page.locator('button[data-testid^="mint-"]')).toHaveCount(0);
    await page.goto("/roles?mock=viewer");
    await expect(page.getByTestId("grant-registry")).toHaveCount(0);
  });
});
