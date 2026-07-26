#!/usr/bin/env node
/**
 * 用结构化 JSON 填充 Skill 中保存的学习通官方导入模板。
 *
 * 依赖 @oai/artifact-tool。通过 CODEX_NODE_MODULES 指向包含该包的 node_modules；
 * 题库官方模板是旧版 .xls，还需要 LibreOffice/soffice 转换为可编辑的 .xlsx。
 */

import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import process from "node:process";
import { spawn } from "node:child_process";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

function usage(message) {
  if (message) console.error(message);
  console.error(
    "用法: fill_official_template.mjs --template-id <question-bank-excel|course-graph-excel> " +
      "--data <input.json> --output <output.xlsx> [--node-modules <dir>] [--soffice <path>]",
  );
  process.exit(2);
}

function parseArgs(argv) {
  const options = {};
  for (let i = 0; i < argv.length; i += 2) {
    const key = argv[i];
    const value = argv[i + 1];
    if (!key?.startsWith("--") || value === undefined) usage(`无效参数: ${key ?? ""}`);
    options[key.slice(2)] = value;
  }
  for (const key of ["template-id", "data", "output"]) {
    if (!options[key]) usage(`缺少 --${key}`);
  }
  return options;
}

async function run(command, args) {
  await new Promise((resolve, reject) => {
    const child = spawn(command, args, { stdio: "inherit" });
    child.on("error", reject);
    child.on("exit", (code) =>
      code === 0 ? resolve() : reject(new Error(`${command} 退出码 ${code}`)),
    );
  });
}

function nonEmpty(value, label) {
  const text = String(value ?? "").trim();
  if (!text) throw new Error(`${label} 不能为空`);
  return text;
}

function joined(value) {
  if (Array.isArray(value)) return value.map((item) => String(item).trim()).filter(Boolean).join(";");
  return String(value ?? "").trim();
}

const QUESTION_TYPES = {
  single: "单选题",
  multiple: "多选题",
  "true-false": "判断题",
  fill: "填空题",
  "short-answer": "简答题",
  单选题: "单选题",
  多选题: "多选题",
  判断题: "判断题",
  填空题: "填空题",
  简答题: "简答题",
};

function questionRows(data) {
  const questions = Array.isArray(data) ? data : data.questions;
  if (!Array.isArray(questions) || questions.length === 0) {
    throw new Error("题库数据必须是非空数组，或包含非空 questions 数组");
  }
  return questions.map((question, index) => {
    const type = QUESTION_TYPES[question.type] ?? question.type;
    if (!type) throw new Error(`questions[${index}].type 不能为空`);
    const options = Array.isArray(question.options) ? question.options : [];
    if (["单选题", "多选题"].includes(type) && options.length < 2) {
      throw new Error(`questions[${index}] 的选择题选项不得少于 2 个`);
    }
    if (options.length > 8) throw new Error(`questions[${index}] 的选项不得超过 8 个`);
    const answer = Array.isArray(question.answer) ? question.answer.join("") : question.answer;
    return [
      joined(question.directory),
      type,
      joined(question.custom_type),
      nonEmpty(question.content, `questions[${index}].content`),
      joined(question.sub_type),
      joined(question.sub_content),
      nonEmpty(answer, `questions[${index}].answer`),
      joined(question.analysis),
      question.difficulty ?? "",
      joined(question.knowledge_points),
      joined(question.tags),
      options.length || "",
      ...Array.from({ length: 8 }, (_, optionIndex) => options[optionIndex] ?? ""),
    ];
  });
}

function graphRows(data) {
  const nodes = Array.isArray(data) ? data : data.nodes;
  if (!Array.isArray(nodes) || nodes.length === 0) {
    throw new Error("图谱数据必须是非空数组，或包含非空 nodes 数组");
  }
  if (nodes.length > 2000) throw new Error("单次图谱导入最多 2000 个知识点");
  return nodes.map((node, index) => {
    const level = Number(node.level);
    if (!Number.isInteger(level) || level < 1 || level > 7) {
      throw new Error(`nodes[${index}].level 必须是 1 到 7 的整数`);
    }
    const row = Array(15).fill("");
    row[level - 1] = nonEmpty(node.name, `nodes[${index}].name`);
    row[7] = joined(node.prerequisites ?? node.prerequisite);
    row[8] = joined(node.postrequisites ?? node.postrequisite);
    row[9] = joined(node.related);
    row[10] = joined(node.tags);
    row[11] = joined(node.cognitive_dimension);
    row[12] = joined(node.category);
    row[13] = joined(node.teaching_objective);
    row[14] = joined(node.description);
    return row;
  });
}

async function importArtifactTool(nodeModules) {
  if (!nodeModules) {
    throw new Error("缺少 --node-modules 或 CODEX_NODE_MODULES，无法加载 @oai/artifact-tool");
  }
  const require = createRequire(import.meta.url);
  const entry = require.resolve("@oai/artifact-tool", { paths: [path.resolve(nodeModules)] });
  return import(pathToFileURL(entry).href);
}

async function main() {
  const options = parseArgs(process.argv.slice(2));
  const scriptDir = path.dirname(new URL(import.meta.url).pathname);
  const skillDir = path.resolve(scriptDir, "..");
  const templatesDir = path.join(skillDir, "assets", "templates");
  const data = JSON.parse(await fs.readFile(path.resolve(options.data), "utf8"));
  const outputPath = path.resolve(options.output);
  if (path.extname(outputPath).toLowerCase() !== ".xlsx") {
    throw new Error("输出文件必须使用 .xlsx 扩展名");
  }

  const artifactTool = await importArtifactTool(
    options["node-modules"] ?? process.env.CODEX_NODE_MODULES,
  );
  let inputPath;
  let rows;
  let sheetName;
  let startRow;
  let clearRange;
  let expectedColumns;
  let tempDir;

  if (options["template-id"] === "question-bank-excel") {
    tempDir = await fs.mkdtemp(path.join(os.tmpdir(), "chaoxing-qbank-"));
    const source = path.join(templatesDir, "question-bank-import.xls");
    const soffice = options.soffice ?? process.env.SOFFICE_PATH ?? "soffice";
    await run(soffice, [
      `-env:UserInstallation=file://${path.join(tempDir, "lo-profile")}`,
      "--headless",
      "--convert-to",
      "xlsx",
      "--outdir",
      tempDir,
      source,
    ]);
    inputPath = path.join(tempDir, "question-bank-import.xlsx");
    rows = questionRows(data);
    sheetName = "课程题库";
    startRow = 2;
    clearRange = "A2:T2001";
    expectedColumns = 20;
  } else if (options["template-id"] === "course-graph-excel") {
    inputPath = path.join(templatesDir, "course-graph-import.xlsx");
    rows = graphRows(data);
    sheetName = "Sheet3";
    startRow = 3;
    clearRange = "A3:O2002";
    expectedColumns = 15;
  } else {
    throw new Error(`未知模板 ID: ${options["template-id"]}`);
  }

  try {
    const input = await artifactTool.FileBlob.load(inputPath);
    const workbook = await artifactTool.SpreadsheetFile.importXlsx(input);
    const sheet = workbook.worksheets.getItem(sheetName);
    if (options["template-id"] === "question-bank-excel") {
      // 官方第 2 行是合并后的黄色说明区；用普通示例行的格式替换，避免首条数据继承巨型行高。
      sheet.getRange("A2:T2").unmerge();
      sheet.getRange("A2:T2").copyFrom(sheet.getRange("A3:T3"), "all");
      sheet.getRange("A2:T2").format.fill = "#FFFFFF";
      sheet.getRange("A2:T2").format.font = { color: "#000000" };
      sheet.getRange("A2:T2").format.rowHeight = 18;
      sheet.getRange("A2:T2").format.wrapText = false;
    }
    sheet.getRange(clearRange).clear({ applyTo: "contents" });
    const endRow = startRow + rows.length - 1;
    const lastColumn = expectedColumns === 20 ? "T" : "O";
    sheet.getRange(`A${startRow}:${lastColumn}${endRow}`).values = rows;

    const errors = await workbook.inspect({
      kind: "match",
      searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
      options: { useRegex: true, maxResults: 50 },
      maxChars: 4000,
    });
    const errorLines = String(errors?.ndjson ?? "")
      .split("\n")
      .filter((line) => line.trim())
      .filter((line) => {
        try {
          return JSON.parse(line).kind !== "notice";
        } catch {
          return true;
        }
      });
    if (errorLines.length) {
      throw new Error(`模板校验发现公式错误:\n${errorLines.join("\n")}`);
    }

    await fs.mkdir(path.dirname(outputPath), { recursive: true });
    const output = await artifactTool.SpreadsheetFile.exportXlsx(workbook);
    await output.save(outputPath);
    console.log(
      JSON.stringify(
        {
          success: true,
          template_id: options["template-id"],
          output: outputPath,
          rows: rows.length,
          source_template: inputPath,
        },
        null,
        2,
      ),
    );
  } finally {
    if (tempDir) await fs.rm(tempDir, { recursive: true, force: true });
  }
}

main().catch((error) => {
  console.error(JSON.stringify({ success: false, error: String(error.message ?? error) }, null, 2));
  process.exit(1);
});
