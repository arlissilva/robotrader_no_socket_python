import React, { useState } from "react";
import axios from "axios";
import { useNavigate } from "react-router-dom";

function Login({ onLogin }) {
  const [usuario, setUsuario] = useState("");
  const [senha, setSenha] = useState("");
  const [carregando, setCarregando] = useState(false);
  const navigate = useNavigate();

  const login = async () => {
    setCarregando(true);
    try {
      const params = new URLSearchParams();
      params.append("username", usuario);
      params.append("password", senha);

      const res = await axios.post("http://host.docker.internal:8000/token", params);
      const token = res.data.access_token;
      localStorage.setItem("token", token);
      onLogin(token); // Atualiza App.jsx
      navigate("/painel");
    } catch (err) {
      alert("❌ Usuário ou senha inválidos.");
    } finally {
      setCarregando(false);
    }
  };

  const handleEnter = (e) => {
    if (e.key === "Enter") login();
  };

  return (
    <div style={{ padding: 20, maxWidth: 300, margin: "auto" }}>
      <h2>🔐 Login</h2>
      <input
        placeholder="Usuário"
        value={usuario}
        onChange={e => setUsuario(e.target.value)}
        onKeyDown={handleEnter}
        disabled={carregando}
        style={{ width: "100%", marginBottom: 10 }}
      />
      <input
        placeholder="Senha"
        type="password"
        value={senha}
        onChange={e => setSenha(e.target.value)}
        onKeyDown={handleEnter}
        disabled={carregando}
        style={{ width: "100%", marginBottom: 10 }}
      />
      <button onClick={login} disabled={carregando} style={{ width: "100%" }}>
        {carregando ? "Entrando..." : "Entrar"}
      </button>
    </div>
  );
}

export default Login;



// import React, { useState, useEffect } from "react";
// import axios from "axios";
// import { useNavigate, useLocation } from "react-router-dom";
// import { isTokenValido } from "./auth";

// function Login({ onLogin }) {
//   const [usuario, setUsuario] = useState("");
//   const [senha, setSenha] = useState("");
//   const navigate = useNavigate();
//   const location = useLocation();

//   const login = async () => {
//     try {
//       const res = await axios.post("http://host.docker.internal:8000/token", new URLSearchParams({
//         username: usuario,
//         password: senha
//       }));

//       const token = res.data.access_token;
//       localStorage.setItem("token", token);
//       onLogin(token);
//       navigate("/painel");
//     } catch (err) {
//       alert("Login inválido");
//     }
//   };

//   // Evita redirecionamento em loop se já estiver na rota /painel
//   useEffect(() => {
//     if (isTokenValido() && location.pathname === "/login") {
//       navigate("/painel");
//     }
//   }, [navigate, location]);

//   return (
//     <div style={{ padding: 20 }}>
//       <h2>🔐 Login</h2>
//       <input
//         placeholder="Usuário"
//         value={usuario}
//         onChange={e => setUsuario(e.target.value)}
//       /><br />
//       <input
//         placeholder="Senha"
//         type="password"
//         value={senha}
//         onChange={e => setSenha(e.target.value)}
//       /><br />
//       <button onClick={login}>Entrar</button>
//     </div>
//   );
// }

// export default Login;



// import React, { useState, useEffect } from "react";
// import axios from "axios";
// import { useNavigate } from "react-router-dom";
// import { isTokenValido } from "./auth";

// function Login({ onLogin }) {
//   const [usuario, setUsuario] = useState("");
//   const [senha, setSenha] = useState("");
//   const navigate = useNavigate();

//   const login = async () => {
//     try {
//       const res = await axios.post("http://host.docker.internal:8000/token", new URLSearchParams({
//         username: usuario,
//         password: senha
//       }));

//       const token = res.data.access_token;
//       localStorage.setItem("token", token);
//       onLogin(token);
//       navigate("/painel");
//     } catch (err) {
//       alert("Login inválido");
//     }
//   };

//   // Se já estiver logado e token válido, redireciona
//   useEffect(() => {
//     if (isTokenValido()) {
//       navigate("/painel");
//     }
//   }, [navigate]);

//   return (
//     <div style={{ padding: 20 }}>
//       <h2>🔐 Login</h2>
//       <input
//         placeholder="Usuário"
//         value={usuario}
//         onChange={e => setUsuario(e.target.value)}
//       /><br />
//       <input
//         placeholder="Senha"
//         type="password"
//         value={senha}
//         onChange={e => setSenha(e.target.value)}
//       /><br />
//       <button onClick={login}>Entrar</button>
//     </div>
//   );
// }

// export default Login;


// import React, { useState, useEffect } from "react";
// import axios from "axios";
// import { useNavigate } from "react-router-dom";

// function Login({ onLogin }) {
//   const [usuario, setUsuario] = useState("");
//   const [senha, setSenha] = useState("");
//   const navigate = useNavigate();

//   const login = async () => {
//     try {
//       const res = await axios.post("http://host.docker.internal:8000/token", new URLSearchParams({
//         username: usuario,
//         password: senha
//       }));

//       const token = res.data.access_token;
//       localStorage.setItem("token", token);
//       onLogin(token);         // atualiza estado em App
//       navigate("/painel");    // redireciona após login
//     } catch (err) {
//       alert("Login inválido");
//     }
//   };

//   // Se já estiver logado, redireciona automaticamente
//   useEffect(() => {
//     if (localStorage.getItem("token")) {
//       navigate("/painel");
//     }
//   }, [navigate]);

//   return (
//     <div style={{ padding: 20 }}>
//       <h2>🔐 Login</h2>
//       <input
//         placeholder="Usuário"
//         value={usuario}
//         onChange={e => setUsuario(e.target.value)}
//       /><br />
//       <input
//         placeholder="Senha"
//         type="password"
//         value={senha}
//         onChange={e => setSenha(e.target.value)}
//       /><br />
//       <button onClick={login}>Entrar</button>
//     </div>
//   );
// }

// export default Login;
