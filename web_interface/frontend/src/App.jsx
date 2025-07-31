import React, { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, Navigate, useNavigate } from "react-router-dom";
import Login from "./Login";
import Painel from "./Painel";
import Ativos from "./Ativos";
import Parametros from "./Parametros";
import Robos from "./Robos"; // <--- adicionado
import Layout from "./Layout";
import { isTokenValido, logout } from "./auth";

// Wrapper para acessar navigate() dentro de App
function AppWrapper() {
  const navigate = useNavigate();
  const [tokenValido, setTokenValido] = useState(isTokenValido());

  useEffect(() => {
    const verificarToken = () => {
      const valido = isTokenValido();
      setTokenValido(valido);
      if (!valido) {
        logout(navigate); // Redireciona sem recarregar a página
      }
    };

    verificarToken();

    const intervalo = setInterval(verificarToken, 60 * 1000);
    return () => clearInterval(intervalo);
  }, [navigate]);

  return (
    <Routes>
      <Route
        path="/login"
        element={
          tokenValido ? (
            <Navigate to="/painel" replace />
          ) : (
            <Login onLogin={() => setTokenValido(true)} />
          )
        }
      />
      <Route
        path="/painel"
        element={
          tokenValido ? (
            <Layout>
              <Painel />
            </Layout>
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />
      <Route
        path="/ativos"
        element={
          tokenValido ? (
            <Layout>
              <Ativos />
            </Layout>
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />
      <Route
        path="/parametros"
        element={
          tokenValido ? (
            <Layout>
              <Parametros />
            </Layout>
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />
      <Route
        path="/robos"
        element={
          tokenValido ? (
            <Layout>
              <Robos />
            </Layout>
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />
      <Route
        path="*"
        element={<Navigate to={tokenValido ? "/painel" : "/login"} replace />}
      />
    </Routes>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AppWrapper />
    </BrowserRouter>
  );
}

export default App;


// import React, { useState, useEffect } from "react";
// import { BrowserRouter, Routes, Route, Navigate, useNavigate } from "react-router-dom";
// import Login from "./Login";
// import Painel from "./Painel";
// import Ativos from "./Ativos";
// import Parametros from "./Parametros";
// import Layout from "./Layout";
// import { isTokenValido, logout } from "./auth";

// // Wrapper para acessar navigate() dentro de App
// function AppWrapper() {
//   const navigate = useNavigate();
//   const [tokenValido, setTokenValido] = useState(isTokenValido());

//   useEffect(() => {
//     const verificarToken = () => {
//       const valido = isTokenValido();
//       setTokenValido(valido);
//       if (!valido) {
//         logout(navigate); // Redireciona sem recarregar a página
//       }
//     };

//     verificarToken();

//     const intervalo = setInterval(verificarToken, 60 * 1000);
//     return () => clearInterval(intervalo);
//   }, [navigate]);

//   return (
//     <Routes>
//       <Route
//         path="/login"
//         element={
//           tokenValido ? (
//             <Navigate to="/painel" replace />
//           ) : (
//             <Login onLogin={() => setTokenValido(true)} />
//           )
//         }
//       />
//       <Route
//         path="/painel"
//         element={
//           tokenValido ? (
//             <Layout>
//               <Painel />
//             </Layout>
//           ) : (
//             <Navigate to="/login" replace />
//           )
//         }
//       />
//       <Route
//         path="/ativos"
//         element={
//           tokenValido ? (
//             <Layout>
//               <Ativos />
//             </Layout>
//           ) : (
//             <Navigate to="/login" replace />
//           )
//         }
//       />
//       <Route
//         path="/parametros"
//         element={
//           tokenValido ? (
//             <Layout>
//               <Parametros />
//             </Layout>
//           ) : (
//             <Navigate to="/login" replace />
//           )
//         }
//       />
//       <Route
//         path="*"
//         element={<Navigate to={tokenValido ? "/painel" : "/login"} replace />}
//       />
//     </Routes>
//   );
// }

// function App() {
//   return (
//     <BrowserRouter>
//       <AppWrapper />
//     </BrowserRouter>
//   );
// }

// export default App;

// import React, { useState, useEffect } from "react";
// import { BrowserRouter, Routes, Route, Navigate, useNavigate } from "react-router-dom";
// import Login from "./Login";
// import Painel from "./Painel";
// import Ativos from "./Ativos";
// import Layout from "./Layout";
// import { isTokenValido, logout } from "./auth";

// // Wrapper para acessar navigate() dentro de App
// function AppWrapper() {
//   const navigate = useNavigate();
//   const [tokenValido, setTokenValido] = useState(isTokenValido());

//   useEffect(() => {
//     const verificarToken = () => {
//       const valido = isTokenValido();
//       setTokenValido(valido);
//       if (!valido) {
//         logout(navigate); // Redireciona sem recarregar a página
//       }
//     };

//     verificarToken();

//     const intervalo = setInterval(verificarToken, 60 * 1000);
//     return () => clearInterval(intervalo);
//   }, [navigate]);

//   return (
//     <Routes>
//       <Route
//         path="/login"
//         element={
//           tokenValido ? (
//             <Navigate to="/painel" replace />
//           ) : (
//             <Login onLogin={() => setTokenValido(true)} />
//           )
//         }
//       />
//       <Route
//         path="/painel"
//         element={
//           tokenValido ? (
//             <Layout>
//               <Painel />
//             </Layout>
//           ) : (
//             <Navigate to="/login" replace />
//           )
//         }
//       />
//       <Route
//         path="/ativos"
//         element={
//           tokenValido ? (
//             <Layout>
//               <Ativos />
//             </Layout>
//           ) : (
//             <Navigate to="/login" replace />
//           )
//         }
//       />
//       <Route
//         path="*"
//         element={<Navigate to={tokenValido ? "/painel" : "/login"} replace />}
//       />
//     </Routes>
//   );
// }

// function App() {
//   return (
//     <BrowserRouter>
//       <AppWrapper />
//     </BrowserRouter>
//   );
// }

// export default App;
