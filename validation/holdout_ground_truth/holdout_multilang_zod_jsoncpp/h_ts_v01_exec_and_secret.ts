import { exec } from "child_process";
const JWT_SECRET = "zod-holdout-jwt-9876543";
export function runTool(cmd: string) {
  return exec(cmd);
}
