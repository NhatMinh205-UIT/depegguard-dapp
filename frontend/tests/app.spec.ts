// Kiểm giao diện thật: React -> FastAPI -> Hardhat node. Ví dùng connector mock (?mock=...) thay MetaMask.
import { expect, test, type Page } from "@playwright/test";

const PUBLISHER = "0x70997970C51812dc3A010C7d01b50e0d17dc79C8";
const MINTER = "0x90F79bf6EB2c4f870365E785982E1f101E93b906";
const shot = (page: Page, name: string) => page.screenshot({ path: `test-results/screens/${name}.png`, fullPage: true });

test("Tổng quan: số liệu khớp API, hoạt động gần đây, provenance", async ({ page, request }) => {
  const d = await (await request.get("/api/dashboard")).json();
  await page.goto("/");
  await expect(page.getByTestId("kpi-total")).toHaveText(String(d.total));
  await expect(page.getByTestId("kpi-confirmed")).toHaveText(String(d.confirmed));
  await expect(page.getByTestId("kpi-nodepeg")).toHaveText(String(d.noDepeg));
  expect(d.total).toBeGreaterThanOrEqual(5);
  await expect(page.getByTestId("activity").locator("tbody tr").first()).toBeVisible();
  // Bảng hiện 6 việc mới nhất, khớp đúng 6 việc đầu của API (không phụ thuộc lượt trước đã làm gì trên chuỗi)
  const act = await (await request.get("/api/activity?limit=6")).json();
  await expect(page.getByTestId("activity").locator("tbody tr")).toHaveCount(act.items.length);
  await expect(page.getByTestId("activity").locator("tbody tr").first()).toContainText(`#${act.items[0].alertId}`);
  await expect(page.getByTestId("prov-status")).toHaveText("Provenance khớp");
  await expect(page.getByTestId("transparency")).toContainText("Ca không bắt được");
  await expect(page.getByTestId("network")).toContainText("Hardhat local");
  await shot(page, "1-tong-quan");
});

test("Cảnh báo: lọc coin, mở chi tiết, tab dữ liệu mẫu", async ({ page }) => {
  await page.goto("/alerts");
  const rows = page.getByTestId("alert-row");
  await expect(rows.first()).toBeVisible();
  const all = await rows.count();
  await page.getByTestId("coin-filter").getByRole("button", { name: /^USDC/ }).click();
  await expect(rows.first()).toContainText("USDC");
  expect(await rows.count()).toBeLessThan(all);
  await page.getByTestId("coin-filter").getByRole("button", { name: /^USDe/ }).click();
  await expect(page.getByText("ca không bắt được")).toBeVisible();
  await page.getByTestId("coin-filter").getByRole("button", { name: /^Tất cả/ }).click();
  await rows.first().click();
  await expect(page.getByText("Gói bằng chứng (CID)")).toBeVisible();
  // Cảnh báo do seed tạo dùng CID thử: mục Bằng chứng báo rõ không có gói, không vỡ trang
  await expect(page.getByTestId("evidence-error")).toContainText("không phải CID IPFS hợp lệ");
  await expect(page.getByTestId("alerts-table")).toContainText("#1");
  await shot(page, "2-canh-bao");

  await page.getByTestId("tab-samples").click();
  await expect(page.getByTestId("samples-table").locator("tbody tr")).toHaveCount(14);
  await expect(page.getByTestId("sample-status").filter({ hasText: "Chưa công bố" }).first()).toBeVisible();
  await shot(page, "3-du-lieu-mau");
});

test("Vai trò: hai sổ quyền, tra cứu ví, ma trận", async ({ page }) => {
  await page.goto("/roles");
  await expect(page.getByTestId("members-PUBLISHER")).toContainText(PUBLISHER.slice(0, 6));
  await expect(page.getByTestId("members-MINTER")).toContainText(MINTER.slice(0, 6));
  await page.getByTestId("lookup-input").fill(MINTER.toLowerCase());
  await page.getByTestId("lookup-submit").click();
  await expect(page.getByTestId("lookup-result")).toContainText("MINTER");
  await page.getByTestId("lookup-input").fill("abc");
  await page.getByTestId("lookup-submit").click();
  await expect(page.getByTestId("lookup-result")).toContainText("Không phải địa chỉ Ethereum hợp lệ");
  await expect(page.locator("table.matrix tbody tr")).toHaveCount(10);
  await shot(page, "4-vai-tro");
});

test("Đăng nhập SIWE: kết nối ví -> ký -> thấy role on-chain -> đăng xuất", async ({ page }) => {
  await page.goto("/roles?mock=publisher");
  await page.getByTestId("connect").click();
  await page.getByTestId("wallet").click();
  await page.getByTestId("login").click();
  await expect(page.getByTestId("signed-in")).toBeVisible();
  await expect(page.getByTestId("my-roles")).toHaveText("PUBLISHER");
  await expect(page.getByTestId("my-ledger")).toContainText("PUBLISHER");
  expect(await page.evaluate(() => document.cookie)).not.toContain("dg_session"); // cookie HttpOnly
  await shot(page, "5-dang-nhap");
  await page.getByTestId("logout").click();
  await expect(page.getByTestId("login")).toBeVisible();
  expect((await page.request.get("/api/auth/me")).status()).toBe(401);
});

test("Giao diện tối", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");
  await expect(page.getByTestId("kpi-total")).not.toHaveText("–");
  const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  expect(bg).toBe("rgb(14, 18, 23)");
  await shot(page, "6-tong-quan-toi");
});
