# `media8-engine-client`

Cliente leve (**zero dependências externas**, Python 3.10+ + `curl`) para produzir vídeos no padrão **Media8 Studio** usando o servidor **`media8-engine`** (`:8780` + RTX 5070) tanto localmente no **`Havenox-PC`** (`http://localhost:8780`) quanto em qualquer computador da rede local como o **PC da Shay** (`http://192.168.18.18:8780`).

---

## Como Instalar (Prompt de Inicialização em 1 Passo)

1. Clone este repositório no computador de destino e abra a pasta como projeto no Antigravity (ou Cursor / Claude Code / Codex):
   ```bash
   git clone git@github.com:Havenox/media8-engine-client.git
   ```
2. No **primeiro chat** dentro deste projeto, copie e envie exatamente o prompt abaixo:

```text
Prepare este computador para usar o media8-engine-client seguindo estes passos:

1. Verifique se Python 3 (python ou python3) e curl (curl.exe no Windows ou curl no macOS/Linux) estão disponíveis no PATH. Se o Python 3 não estiver instalado, proponha a instalação após minha confirmação.
2. Confira se `python m8.py --help` executa normalmente.
3. Pergunte via `ask_question` (ou no chat caso não haja modal) informando:
   - Se este computador é o próprio servidor Havenox-PC (`http://localhost:8780`) ou um PC na rede local (`http://192.168.18.18:8780`)
   - O caminho completo da **pasta de entrada** (onde vou colocar vídeos brutos / referências)
   - O caminho completo da **pasta de saída** (onde os vídeos finais aprovados serão salvos)
4. Salve a configuração em `.env` com:
   `python m8.py config --url "<url>" --input-dir "<pasta_entrada>" --output-dir "<pasta_saida>" --create-dirs`
5. Rode `python m8.py check` e `python m8.py brand-kits` para validar conexão com a GPU RTX 5070, todos os 5 satélites e os Brand Kits disponíveis.
6. Confirme que está tudo pronto e me lembre que nos próximos chats basta eu pedir para editar um vídeo informando o tema, referência ou arquivos na pasta de entrada.
```

---

## Comandos Principais (`m8.py`)

```bash
# Configuração & Saúde
python m8.py config --show
python m8.py check
python m8.py brand-kits
python m8.py sfx-types

# Projeto & Ingestão Streaming (SHA-256)
python m8.py init meu-corte
python m8.py upload meu-corte                          # envia M8_INPUT_DIR -> inbox/
python m8.py upload meu-corte ref.mp4 --target references
python m8.py files meu-corte

# Corte na Onda, Transcrição & Curadoria Visual
python m8.py noise-check meu-corte
python m8.py wave-cut meu-corte --edl edl_manual.json
python m8.py transcribe meu-corte
python m8.py words meu-corte --table
python m8.py contact-sheet meu-corte                   # baixa .cache/meu-corte/contact_sheet.jpg
python m8.py slice-broll meu-corte --source inbox/broll.mp4 --start 10 --duration 6.5 --out cena1.mp4
python m8.py cutout meu-corte --start 0 --duration 5.5 --out hook_fg.webm

# Compilação, Studio & Render + QA OCR GPU
python m8.py compile meu-corte --spec project.spec.json
python m8.py render meu-corte --quality delivery       # baixa portao.png + final.mp4 aprovado

# Storage Tiering Explícito (RustFS S3)
python m8.py storage meu-corte
python m8.py tier meu-corte --to WARM
python m8.py tier meu-corte --to COLD
```
