from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from passlib.context import CryptContext
from database import SessionLocal, User, AccessRule
from ldap_auth import authenticate
import uvicorn

app = FastAPI(title="PAM Portal")
# Clé secrète pour signer les cookies de session (à changer en prod)
app.add_middleware(SessionMiddleware, secret_key="change-me-en-prod-cle-secrete-longue")

templates = Jinja2Templates(directory="templates")
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


# --- Page de login ---
@app.get("/", response_class=HTMLResponse)
def login_page(request: Request):
    # Déjà connecté ? -> direct au dashboard
    if request.session.get("user_id"):
        return RedirectResponse("/dashboard", status_code=303)
    return templates.TemplateResponse(request, "login.html", {"error": None})

#Traitement de login 
@app.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...)):
    # --- ÉTAPE 1 : authentification via Active Directory ---
    ad_result = authenticate(username, password)
    if ad_result is None:
        # Mot de passe faux, ou pas membre d'un groupe PAM autorisé
        return templates.TemplateResponse(
            request, "login.html", {"error": "Identifiants incorrects ou accès non autorisé"}
        )

    # --- ÉTAPE 2 : provisioning just-in-time ---
    # L'AD a validé l'identité et donné le rôle.
    # On cherche la fiche locale ; si elle n'existe pas, on la crée.
    db = SessionLocal()
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        # Première connexion : on crée la fiche (SANS mot de passe)
        user = User(username=username, role=ad_result["role"], password_hash="")
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        # Fiche existante : on met à jour le rôle au cas où il aurait changé dans l'AD
        user.role = ad_result["role"]
        db.commit()

    user_id = user.id
    db.close()

    # --- ÉTAPE 3 : ouverture de la session ---
    request.session["user_id"] = user_id
    request.session["username"] = username
    request.session["role"] = ad_result["role"]
    return RedirectResponse("/dashboard", status_code=303)

# --- Tableau de bord (protégé) ---
@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    if not request.session.get("user_id"):
        return RedirectResponse("/", status_code=303)

    db = SessionLocal()
    user_id = request.session["user_id"]
    role = request.session["role"]

    # On récupère les cibles accessibles de DEUX façons :
    #  1. par règle nominative (user_id == moi)
    #  2. par héritage de rôle (role == mon rôle)
    rules = db.query(AccessRule).filter(
        (AccessRule.user_id == user_id) | (AccessRule.role == role)
    ).all()

    # Un même serveur pourrait être couvert par deux règles : on dé-doublonne.
    targets = list({rule.target.id: rule.target for rule in rules}.values())
    db.close()
    return templates.TemplateResponse(
        request, "dashboard.html",
        {"username": request.session["username"],
         "role": request.session["role"],
         "targets": targets}
    )


# --- Déconnexion ---
@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/", status_code=303)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
