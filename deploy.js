const { exec } = require('child_process');
const fs = require('fs');
const path = require('path');

// User provided token
const VERCEL_TOKEN = "sdPYDH0zfjeX2uotHL2dYrKO";

console.log("🚀 Starting deployment to Vercel...");

// Check if Vercel CLI is installed
exec('npx vercel --version', (error, stdout, stderr) => {
    if (error) {
        console.log("⚠️ Vercel CLI not found. Installing...");
        installAndDeploy();
    } else {
        console.log(`✅ Vercel CLI found: ${stdout.trim()}`);
        deploy();
    }
});

function installAndDeploy() {
    const child = exec('npm install -g vercel', (error, stdout, stderr) => {
        if (error) {
            console.error(`❌ Installation failed: ${error.message}`);
            return;
        }
        console.log("✅ Vercel CLI installed.");
        deploy();
    });

    child.stdout.on('data', data => console.log(data.toString()));
}

function deploy() {
    console.log("📦 Deploying to production...");

    // Using npx vercel to ensure we use the local or npx version if global acts up
    // Adding --prod to deploy to production
    // Adding --token to use the provided token
    // Adding --yes to skip confirmation prompts
    const cmd = `npx vercel --prod --token ${VERCEL_TOKEN} --yes`;

    const child = exec(cmd, { cwd: __dirname }, (error, stdout, stderr) => {
        if (error) {
            console.error(`❌ Deployment failed: ${error.message}`);
            console.error(stderr);
            return;
        }
        console.log("✅ Deployment successful!");
        console.log(stdout);
        console.log("\n🌐 Your API and Interface should now be live.");
    });

    child.stdout.on('data', data => console.log(data.toString()));
    child.stderr.on('data', data => console.error(data.toString()));
}
