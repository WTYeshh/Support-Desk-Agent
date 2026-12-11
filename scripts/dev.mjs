import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const root = process.cwd();
const winVenvPython = path.join(root, ".venv", "Scripts", "python.exe");
const unixVenvPython = path.join(root, ".venv", "bin", "python");
const pythonBin = fs.existsSync(winVenvPython)
  ? winVenvPython
  : fs.existsSync(unixVenvPython)
  ? unixVenvPython
  : "python";

const apiProc = spawn(
  pythonBin,
  ["-m", "uvicorn", "api.index:app", "--host", "127.0.0.1", "--port", "8000", "--reload"],
  { stdio: "inherit" }
);

const webProc = spawn(
  process.platform === "win32" ? "npm.cmd" : "npm",
  ["--prefix", "frontend", "run", "dev", "--", "--port", "5173"],
  { stdio: "inherit", shell: process.platform === "win32" }
);

const shutdown = () => {
  apiProc.kill();
  webProc.kill();
  process.exit(0);
};

process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
apiProc.on("exit", (code) => {
  if (code) process.exit(code);
});
