export function isTokenValido() {
  const token = localStorage.getItem("token");
  if (!token) return false;

  try {
    // Corrige padding e decodifica base64 corretamente
    const base64 = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const decoded = atob(base64.padEnd(base64.length + (4 - (base64.length % 4)) % 4, "="));
    const payload = JSON.parse(decodeURIComponent(escape(decoded)));

    const exp = payload.exp * 1000;
    return Date.now() < exp;
  } catch (e) {
    console.warn("Erro ao verificar token:", e);
    return false;
  }
}

// Permite redirecionamento programático com navigate() opcional
export function logout(navigate = null) {
  localStorage.removeItem("token");
  if (navigate) {
    navigate("/login", { replace: true });
  } else {
    window.location.href = "/login";
  }
}




// export function isTokenValido() {
//   const token = localStorage.getItem("token");
//   if (!token) return false;

//   try {
//     const base64 = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
//     const payload = JSON.parse(decodeURIComponent(atob(base64).split("").map(function(c) {
//       return "%" + ("00" + c.charCodeAt(0).toString(16)).slice(-2);
//     }).join("")));
//     const exp = payload.exp * 1000;
//     return Date.now() < exp;
//   } catch (e) {
//     console.warn("Erro ao verificar token:", e);
//     return false;
//   }
// }

// export function logout() {
//   localStorage.removeItem("token");
//   window.location.href = "/login";
// }


// export function isTokenValido() {
//   const token = localStorage.getItem("token");
//   if (!token) return false;

//   try {
//     const payload = JSON.parse(atob(token.split(".")[1]));
//     const exp = payload.exp * 1000;
//     return Date.now() < exp;
//   } catch {
//     return false;
//   }
// }

// export function logout() {
//   localStorage.removeItem("token");
//   window.location.href = "/login";
// }
