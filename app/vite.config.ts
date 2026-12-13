import { defineConfig, type Plugin } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { createReadStream, existsSync } from "node:fs";
import { resolve, normalize } from "node:path";
import { fileURLToPath } from "node:url";

const repo = fileURLToPath(new URL("..", import.meta.url));

// Development in a normal browser (no Tauri): the mock bot shows the game screenshots kept in
// reference/. Only `npm run dev` serves them; nothing of this is in the built app.
function devReference(): Plugin {
  return {
    name: "rami-dev-reference",
    apply: "serve",
    configureServer(server) {
      server.middlewares.use("/dev-reference/", (req, res, next) => {
        const file = normalize(resolve(repo, "reference", decodeURIComponent((req.url || "").split("?")[0].slice(1))));
        if (!file.startsWith(resolve(repo, "reference")) || !existsSync(file)) return next();
        res.setHeader("Content-Type", "image/png");
        createReadStream(file).pipe(res);
      });
    },
  };
}

export default defineConfig({
  plugins: [svelte(), devReference()],
  clearScreen: false,
  server: { port: 5173, strictPort: true, host: "127.0.0.1", fs: { allow: [repo] } },
  build: { target: "es2022", outDir: "dist", emptyOutDir: true, chunkSizeWarningLimit: 2000 },
});
