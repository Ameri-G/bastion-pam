from ldap_auth import authenticate

# Teste les 3 comptes + un mauvais mot de passe
for user, pwd in [("j.martin", "MotDePasse_Exemple"),
                  ("auditeur1", "MotDePasse_Exemple"),
                  ("approbateur1", "MotDePasse_Exemple"),
                  ("j.martin", "mauvais_mdp")]:
    result = authenticate(user, pwd)
    print(f"{user:10} / {pwd:15} -> {result}")
