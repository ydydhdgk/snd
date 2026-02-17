import os
import shutil
import uuid
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from github import Github, InputGitTreeElement

# ================= Настройки =================
GITHUB_TOKEN = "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"  # вставь свой токен
GITHUB_ORG = None  # None для личного аккаунта

app = FastAPI()

# Раздача статических файлов (upload.html)
app.mount("/", StaticFiles(directory=".", html=True), name="static")

# ================= Вспомогательные функции =================
def create_unique_repo_name():
    return f"user-site-{uuid.uuid4().hex[:8]}"

def prepare_site_files(photo_file: UploadFile, music_file: UploadFile):
    tmp_dir = f"temp_{uuid.uuid4().hex[:8]}"
    os.makedirs(tmp_dir + "/assets")

    # Сохраняем файлы
    with open(f"{tmp_dir}/assets/photo.jpg", "wb") as f:
        f.write(photo_file.file.read())
    with open(f"{tmp_dir}/assets/music.mp3", "wb") as f:
        f.write(music_file.file.read())

    # Копируем шаблон
    shutil.copy("template/index.html", f"{tmp_dir}/index.html")
    return tmp_dir

def push_to_github(tmp_dir, repo_name):
    g = Github(GITHUB_TOKEN)
    if GITHUB_ORG:
        org = g.get_organization(GITHUB_ORG)
        repo = org.create_repo(repo_name, private=False)
    else:
        user = g.get_user()
        repo = user.create_repo(repo_name, private=False)

    # Подготавливаем файлы
    files_to_upload = []
    for root, _, files in os.walk(tmp_dir):
        for file in files:
            path_on_github = os.path.relpath(os.path.join(root, file), tmp_dir)
            with open(os.path.join(root, file), "rb") as f:
                content = f.read()
            files_to_upload.append(InputGitTreeElement(path_on_github, '100644', 'blob', content))

    # Создаем коммит
    master_ref = repo.get_git_ref("heads/main")
    base_tree = repo.get_git_tree(master_ref.object.sha)
    tree = repo.create_git_tree(files_to_upload, base_tree)
    parent = repo.get_git_commit(master_ref.object.sha)
    commit = repo.create_git_commit("Добавлен новый сайт", tree, [parent])
    master_ref.edit(commit.sha)

    return f"https://{repo.owner.login}.github.io/{repo.name}/"

# ================= Маршрут загрузки =================
@app.post("/upload")
async def upload(photo: UploadFile = File(...), music: UploadFile = File(...)):
    try:
        tmp_dir = prepare_site_files(photo, music)
        repo_name = create_unique_repo_name()
        url = push_to_github(tmp_dir, repo_name)
        shutil.rmtree(tmp_dir)
        return JSONResponse({"success": True, "url": url})
    except Exception as e:
        return JSONResponse({"success": False, "error": str(e)})
