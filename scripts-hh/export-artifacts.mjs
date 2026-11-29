// Xuất artifact chuẩn từ build Hardhat 3 (G0, docs/KE_HOACH_CHOT_2026-11-14.md §C.4).
//
//   npm run artifacts:build      (= hardhat build --build-profile production && node scripts-hh/export-artifacts.mjs)
//
// Đầu vào : build-hh/artifacts/ (artifact hh3-artifact-1 + build-info hh3-sol-build-info-1)
// Đầu ra  : build-hh/export/      (gitignore; G0 CHƯA ghi đè deployments/abi/)
//   <Tên>.json            ABI dạng mảng, cùng định dạng deployments/abi/<Tên>.json
//   <Tên>.artifact.json   {_format, contractName, sourceName, inputSourceName, abi, bytecode, deployedBytecode,
//                          immutableReferences, buildInfoId}
//   build.json            compiler + settings, sha256 từng nguồn đã biên dịch, phiên bản dependency, git
//
// Ổn định: cùng đầu vào cho cùng byte đầu ra. Trường biến động có chủ đích: git.baseCommit,
// git.dirtyRelevantPaths (theo trạng thái repo) và toolchain.node (theo máy). Không ghi thời gian.
// Không ghi đường dẫn tuyệt đối hay giá trị bí mật: exporter tự kiểm và dừng nếu thấy.
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const ARTIFACTS = join(ROOT, "build-hh", "artifacts");
const OUT = join(ROOT, "build-hh", "export");
const EXPORT_FORMAT = "depegguard-artifact-1";
const BUILD_FORMAT = "depegguard-build-1";
// Đường dẫn thay đổi bytecode/ABI: dirty ở đây nghĩa là export không chỉ phản ánh baseCommit.
const RELEVANT_PATHS = ["contracts", "hardhat.config.ts", "package.json", "package-lock.json"];

function fail(msg) {
  console.error(`export-artifacts: ${msg}`);
  process.exit(1);
}

const sha256 = (data) => createHash("sha256").update(data).digest("hex");
const readJson = (p) => JSON.parse(readFileSync(p, "utf8"));

// JSON khoá sắp xếp, thụt 2 ô, xuống dòng cuối: đầu ra không phụ thuộc thứ tự duyệt.
function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.keys(value).sort().map((k) => [k, canonical(value[k])]));
  }
  return value;
}
const dump = (value, sortKeys = true) => JSON.stringify(sortKeys ? canonical(value) : value, null, 2) + "\n";

function walk(dir) {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
}

// Không trim đầu chuỗi: dòng porcelain bắt đầu bằng mã trạng thái 2 ký tự, có thể là khoảng trắng (" M ...").
function git(args) {
  try {
    return execFileSync("git", args, { cwd: ROOT, encoding: "utf8" }).replace(/\s+$/, "");
  } catch {
    return null;
  }
}

function pkgVersion(name) {
  const p = join(ROOT, "node_modules", ...name.split("/"), "package.json");
  if (!existsSync(p)) fail(`thiếu node_modules/${name} (chạy npm ci)`);
  return readJson(p).version;
}

if (!existsSync(ARTIFACTS)) fail("chưa có build-hh/artifacts. Chạy: npm run hh:build");

// --- artifact từng contract của dự án ---------------------------------------------------------------
// Chỉ build-info mà artifact HIỆN TẠI trỏ tới (buildInfoId) mới được đọc: thư mục build-info có thể còn tệp của
// lần build trước (profile khác, nguồn cũ), đọc cả thư mục sẽ lẫn nguồn cũ vào export.
const artifactFiles = walk(join(ARTIFACTS, "contracts")).filter((p) => p.endsWith(".json"));
const artifacts = artifactFiles.sort().map((p) => {
  const a = readJson(p);
  if (a._format !== "hh3-artifact-1") fail(`${relative(ROOT, p)} có định dạng lạ ${a._format}`);
  return a;
}).filter((a) => a.bytecode && a.bytecode !== "0x"); // interface/abstract: không deploy được
if (artifacts.length === 0) fail("không có contract nào có bytecode");

// --- build-info được tham chiếu: compiler, settings, nguồn ------------------------------------------
const buildInfoDir = join(ARTIFACTS, "build-info");
const buildInfos = [...new Set(artifacts.map((a) => a.buildInfoId))].sort().map((id) => {
  const p = join(buildInfoDir, `${id}.json`);
  if (!existsSync(p)) fail(`không thấy build-info ${id} mà artifact trỏ tới`);
  const bi = readJson(p);
  if (bi._format !== "hh3-sol-build-info-1") fail(`build-info ${bi.id} có định dạng lạ ${bi._format}`);
  if (bi.id !== id) fail(`build-info ${id} có id bên trong khác tên tệp (${bi.id})`);
  return bi;
});

let compiler = null;
const sources = {};
for (const bi of buildInfos) {
  const { outputSelection, ...settings } = bi.input.settings; // outputSelection không ảnh hưởng bytecode
  const current = { type: bi.compilerType, version: bi.solcVersion, longVersion: bi.solcLongVersion, settings };
  if (compiler === null) compiler = current;
  else if (dump(compiler) !== dump(current)) fail(`build-info ${bi.id} dùng compiler/settings khác các build-info còn lại`);
  for (const [sourceName, src] of Object.entries(bi.input.sources)) {
    if (typeof src.content !== "string") fail(`build-info ${bi.id} thiếu nội dung nguồn ${sourceName}`);
    const digest = sha256(Buffer.from(src.content, "utf8"));
    if (sources[sourceName] && sources[sourceName].sha256 !== digest) fail(`nguồn ${sourceName} khác nhau giữa các build-info`);
    sources[sourceName] = { sha256: digest };
  }
}

const contracts = {};
const exported = [];
for (const a of artifacts) {
  if (contracts[a.contractName]) fail(`trùng tên contract ${a.contractName}`);
  const art = {
    _format: EXPORT_FORMAT,
    contractName: a.contractName,
    sourceName: a.sourceName,
    inputSourceName: a.inputSourceName,
    abi: a.abi,
    bytecode: a.bytecode,
    deployedBytecode: a.deployedBytecode,
    // Vị trí biến immutable trong deployedBytecode (ở đó artifact chứa 0, runtime thật chứa giá trị constructor ghi).
    // Cần để so runtime trên chuỗi với artifact (EQ2, kiểm sau deploy). Rỗng {} nếu contract không có immutable.
    immutableReferences: a.immutableReferences ?? {},
    buildInfoId: a.buildInfoId,
  };
  contracts[a.contractName] = {
    sourceName: a.sourceName,
    buildInfoId: a.buildInfoId,
    abiSha256: sha256(JSON.stringify(canonical(a.abi))),
    bytecodeSha256: sha256(a.bytecode),
    deployedBytecodeSha256: sha256(a.deployedBytecode),
  };
  exported.push(art);
}

// --- git: commit nền và đường dẫn liên quan còn thay đổi chưa commit --------------------------------
const baseCommit = git(["rev-parse", "HEAD"]);
const porcelain = git(["status", "--porcelain", "--", ...RELEVANT_PATHS]);
const dirty = porcelain === null ? null : porcelain.split("\n").filter(Boolean).map((l) => l.slice(3)).sort();

const build = {
  _format: BUILD_FORMAT,
  compiler,
  sources,
  contracts,
  dependencies: { "@openzeppelin/contracts": pkgVersion("@openzeppelin/contracts") },
  toolchain: { hardhat: pkgVersion("hardhat"), node: process.version, buildProfile: "production" },
  git: {
    baseCommit,
    dirtyRelevantPaths: dirty,
    note: "baseCommit chỉ mô tả đúng export khi dirtyRelevantPaths rỗng",
  },
};

// --- ghi, sau khi kiểm không lộ đường dẫn cá nhân ------------------------------------------------------
const files = new Map();
for (const art of exported) {
  files.set(`${art.contractName}.json`, JSON.stringify(art.abi, null, 2) + "\n"); // giữ thứ tự ABI của solc
  files.set(`${art.contractName}.artifact.json`, dump(art));
}
files.set("build.json", dump(build));

const forbidden = [ROOT, ROOT.split(sep).join("/"), process.env.USERPROFILE, process.env.HOME].filter(
  (s) => s && s.length > 3,
);
for (const [name, text] of files) {
  for (const s of forbidden) {
    if (text.includes(s) || text.includes(JSON.stringify(s).slice(1, -1))) fail(`${name} chứa đường dẫn máy cục bộ`);
  }
  if (/[A-Za-z]:\\\\/.test(text)) fail(`${name} chứa đường dẫn tuyệt đối kiểu Windows`);
}

rmSync(OUT, { recursive: true, force: true });
mkdirSync(OUT, { recursive: true });
for (const [name, text] of files) writeFileSync(join(OUT, name), text, "utf8");

console.log(`export-artifacts: ${exported.length} contract -> ${relative(ROOT, OUT).split(sep).join("/")}/`);
for (const art of exported) console.log(`  ${art.contractName}: ${(art.bytecode.length - 2) / 2} byte, ${art.abi.length} mục ABI`);
console.log(`  solc ${compiler.longVersion}, baseCommit ${baseCommit?.slice(0, 7)}, dirty: ${dirty?.length ? dirty.join(", ") : "không"}`);
