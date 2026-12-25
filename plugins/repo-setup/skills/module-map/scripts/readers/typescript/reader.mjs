// Reads the TypeScript files of one folder and prints, per file, what the map needs.
//
//   node reader.mjs <folder of the installed typescript package.json> <root>   stdin: ["a.ts", ...]   stdout: JSON
//   { "<file>": { lines, imports, loads, unresolved, typesOnly, places: [{ start, end, text, kind, line }] } }
//
// imports  files of the list this file names in any import, type-only imports included (the lines on the map)
// loads    the subset still imported after the types are erased (what running this file loads)
// places   where the file can be broken on purpose. start / end are byte offsets, so any language can apply them
//
// A reader for another language prints the same JSON; nothing else in the plugin knows the language.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const [, , packageJson, rootArg] = process.argv;
const ts = createRequire(packageJson)("typescript");
const root = fs.realpathSync(rootArg);
const files = JSON.parse(fs.readFileSync(0, "utf8"));
const known = new Set(files);
const K = ts.SyntaxKind;

const OPPOSITE = {
	[K.EqualsEqualsEqualsToken]: "!==",
	[K.ExclamationEqualsEqualsToken]: "===",
	[K.EqualsEqualsToken]: "!=",
	[K.ExclamationEqualsToken]: "==",
	[K.LessThanToken]: "<=",
	[K.LessThanEqualsToken]: "<",
	[K.GreaterThanToken]: ">=",
	[K.GreaterThanEqualsToken]: ">",
	[K.AmpersandAmpersandToken]: "||",
	[K.BarBarToken]: "&&",
	[K.PlusToken]: "-",
	[K.MinusToken]: "+",
};

const NO_FILES = { ...ts.sys, readDirectory: () => [] }; // only the options are wanted, not the files a tsconfig covers
const optionsByConfig = new Map();
function optionsFor(file) {
	const found = ts.findConfigFile(path.dirname(path.join(root, file)), ts.sys.fileExists);
	// A tsconfig above the copy belongs to something else
	const own = found && !path.relative(root, found).startsWith("..") ? found : "";
	if (!optionsByConfig.has(own))
		optionsByConfig.set(own, own
			? ts.parseJsonConfigFileContent(ts.readConfigFile(own, ts.sys.readFile).config ?? {}, NO_FILES, path.dirname(own), undefined, own).options
			: { module: ts.ModuleKind.Preserve, moduleResolution: ts.ModuleResolutionKind.Bundler });
	return optionsByConfig.get(own);
}

function resolve(name, file, options) {
	const from = path.join(root, file);
	const mode = ts.getImpliedNodeFormatForFile(from, undefined, ts.sys, options);
	const hit = ts.resolveModuleName(name, from, options, ts.sys, undefined, undefined, mode).resolvedModule;
	return hit && path.relative(root, hit.resolvedFileName).split(path.sep).join("/");
}

const importsOf = (text) => ts.preProcessFile(text, true, true).importedFiles.map((f) => f.fileName);

function placesIn(sf) {
	const places = [];
	const bytes = (position) => Buffer.byteLength(sf.text.slice(0, position));
	const add = (start, end, text, kind) =>
		places.push({ start: bytes(start), end: bytes(end), text, kind, line: sf.getLineAndCharacterOfPosition(start).line + 1 });
	const visit = (n) => {
		if (ts.isTypeNode(n) || ts.isInterfaceDeclaration(n) || ts.isTypeAliasDeclaration(n) || ts.isImportDeclaration(n)) return;
		if (ts.isBinaryExpression(n) && OPPOSITE[n.operatorToken.kind])
			add(n.operatorToken.getStart(), n.operatorToken.end, OPPOSITE[n.operatorToken.kind], "operator");
		if (ts.isPrefixUnaryExpression(n) && n.operator === K.ExclamationToken) add(n.getStart(), n.operand.getStart(), "", "negation removed");
		if (n.kind === K.TrueKeyword) add(n.getStart(), n.end, "false", "boolean");
		if (n.kind === K.FalseKeyword) add(n.getStart(), n.end, "true", "boolean");
		if (ts.isIfStatement(n)) add(n.expression.getStart(), n.expression.end, "false", "if never taken");
		if (ts.isConditionalExpression(n)) add(n.condition.getStart(), n.condition.end, "true", "condition fixed");
		if (ts.isThrowStatement(n)) add(n.getStart(), n.end, ";", "throw removed");
		if (ts.isExpressionStatement(n) && (ts.isCallExpression(n.expression) || ts.isAwaitExpression(n.expression)))
			add(n.getStart(), n.end, ";", "call removed");
		ts.forEachChild(n, visit);
	};
	visit(sf);
	return places;
}

const out = {};
for (const file of files) {
	const text = fs.readFileSync(path.join(root, file), "utf8");
	const options = optionsFor(file);
	const erased = ts.transpileModule(text, {
		fileName: file,
		// Of the repository's own options only these decide which imports stay (decorator metadata keeps the import of a
		// constructor parameter's type); others (emitDeclarationOnly) stop the output.
		// Preserve keeps a CommonJS `import x = require("./x")` (as require), which ESNext drops
		compilerOptions: { verbatimModuleSyntax: options.verbatimModuleSyntax, experimentalDecorators: options.experimentalDecorators,
			emitDecoratorMetadata: options.emitDecoratorMetadata, module: ts.ModuleKind.Preserve, target: ts.ScriptTarget.ESNext, jsx: ts.JsxEmit.Preserve, removeComments: true },
	}).outputText;
	const tree = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true);
	const names = importsOf(text);
	// preProcessFile also lists `declare module "./x"`, which extends the types of x without importing it
	for (const s of tree.statements) if (ts.isModuleDeclaration(s) && ts.isStringLiteral(s.name)) names.splice(names.lastIndexOf(s.name.text), 1);
	const inside = (list) => [...new Set(list.map((n) => resolve(n, file, options)))].filter((f) => known.has(f) && f !== file).sort();
	const code = ts.createSourceFile("out.js", erased, ts.ScriptTarget.Latest).statements;
	out[file] = {
		lines: text.split("\n").length - (text.endsWith("\n") ? 1 : 0),
		imports: inside(names),
		loads: inside(importsOf(erased)),
		unresolved: names.filter((n) => n.startsWith(".") && !resolve(n, file, options) && !fs.existsSync(path.join(root, path.dirname(file), n))),
		typesOnly: code.every((s) => ts.isImportDeclaration(s) || ts.isExportDeclaration(s) && !s.moduleSpecifier && !s.exportClause?.elements?.length),
		places: placesIn(tree),
	};
}
process.stdout.write(JSON.stringify(out));
