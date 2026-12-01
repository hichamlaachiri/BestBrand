target = r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\frontend\vite.config.js"
with open(target, 'r', encoding='utf-8') as f:
    content = f.read()

new_content = content.replace("server: {\n    proxy:", "server: {\n    host: true,\n    allowedHosts: true,\n    proxy:")
with open(target, 'w', encoding='utf-8') as f:
    f.write(new_content)

print("Updated vite.config.js successfully!")
