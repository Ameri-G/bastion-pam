from ldap3 import Server, Connection, ALL, SUBTREE

# --- Paramètres de connexion à l'Active Directory ---
AD_HOST = "203.0.113.20"          # IP du contrôleur de domaine (PAM-WD-AD-01)
AD_PORT = 389                  # LDAP en clair (LDAPS 636 viendra plus tard)
AD_DOMAIN = "pam.local"        # nom du domaine
AD_BASE_DN = "OU=PAM,DC=pam,DC=local"   # où chercher nos utilisateurs

# --- Correspondance groupe AD -> rôle portail ---
# ATTENTION : "Admin-PAM" avec "s", conforme à ce qui existe dans l'AD
GROUP_ROLE_MAP = {
    "Admins-PAM": "admin",
    "Auditeurs-PAM": "auditeur",
    "Approbateurs-PAM": "approbateur",
}


def authenticate(username: str, password: str):
    """
    Vérifie un couple login/mot de passe contre l'AD.
    Retourne :
      - un dict {"username":..., "role":...} si tout est bon
      - None si l'authentification échoue OU si l'utilisateur
        n'appartient à aucun groupe PAM autorisé.
    """
    # Le "user principal name" : j.martin@pam.local
    user_upn = f"{username}@{AD_DOMAIN}"

    server = Server(AD_HOST, port=AD_PORT, get_info=ALL)

    # --- ÉTAPE 1 : bind = vérification du mot de passe ---
    # Si le mot de passe est faux, la connexion échoue -> None
    try:
        conn = Connection(server, user=user_upn, password=password, auto_bind=True)
    except Exception:
        return None   # mot de passe invalide ou AD injoignable

    # --- ÉTAPE 2 : on récupère les groupes de l'utilisateur ---
    conn.search(
        search_base=AD_BASE_DN,
        search_filter=f"(sAMAccountName={username})",
        search_scope=SUBTREE,
        attributes=["memberOf"],
    )

    if not conn.entries:
        conn.unbind()
        return None   # utilisateur introuvable dans l'OU PAM

    member_of = conn.entries[0].memberOf.values  # liste des groupes (DN complets)
    conn.unbind()

    # --- ÉTAPE 3 : filtre par groupe + traduction en rôle ---
    # member_of contient des DN du type :
    #   "CN=Admins-PAM,OU=PAM,DC=pam,DC=local"
    # On extrait juste le CN (Admin-PAM) et on cherche dans notre map.
    for group_dn in member_of:
        # on isole le premier CN=... du DN
        cn = group_dn.split(",")[0].replace("CN=", "")
        if cn in GROUP_ROLE_MAP:
            return {"username": username, "role": GROUP_ROLE_MAP[cn]}

    # Aucun groupe PAM trouvé -> accès refusé (pas de provisioning)
    return None
