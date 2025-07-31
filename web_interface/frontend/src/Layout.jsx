import React from "react";
import { Link, useNavigate } from "react-router-dom";

const Layout = ({ children }) => {
  const navigate = useNavigate();

  const logout = () => {
    localStorage.removeItem("token");
    navigate("/login");
  };

  return (
    <div style={{ background: "#121212", color: "#fff", minHeight: "100vh" }}>
      <header style={{
        background: "#1f1f1f",
        padding: "10px 20px",
        display: "flex",
        justifyContent: "space-between",
        alignItems: "center"
      }}>
        <div style={{ fontWeight: "bold" }}>📊 IA Trader</div>
        <nav>
          <Link to="/painel" style={linkStyle}>Painel</Link>
          <Link to="/ativos" style={linkStyle}>Ativos</Link>
          <Link to="/parametros" style={linkStyle}>Parâmetros</Link>
          <Link to="/robos" style={linkStyle}>Robos</Link>
          <button onClick={logout} style={buttonStyle}>Sair</button>
        </nav>
      </header>
      <main style={{ padding: 20 }}>{children}</main>
    </div>
  );
};

const linkStyle = {
  color: "#fff",
  marginRight: 20,
  textDecoration: "none",
};

const buttonStyle = {
  background: "transparent",
  border: "1px solid #ccc",
  color: "#fff",
  padding: "5px 10px",
  cursor: "pointer"
};

export default Layout;


// import React from "react";
// import { Link, useNavigate } from "react-router-dom";

// const Layout = ({ children }) => {
//   const navigate = useNavigate();

//   const logout = () => {
//     localStorage.removeItem("token");
//     navigate("/login");
//   };

//   return (
//     <div style={{ background: "#121212", color: "#fff", minHeight: "100vh" }}>
//       <header style={{
//         background: "#1f1f1f",
//         padding: "10px 20px",
//         display: "flex",
//         justifyContent: "space-between",
//         alignItems: "center"
//       }}>
//         <div style={{ fontWeight: "bold" }}>📊 IA Trader</div>
//         <nav>
//           <Link to="/painel" style={linkStyle}>Painel</Link>
//           <Link to="/ativos" style={linkStyle}>Ativos</Link>
//           <button onClick={logout} style={buttonStyle}>Sair</button>
//         </nav>
//       </header>
//       <main style={{ padding: 20 }}>{children}</main>
//     </div>
//   );
// };

// const linkStyle = {
//   color: "#fff",
//   marginRight: 20,
//   textDecoration: "none",
// };

// const buttonStyle = {
//   background: "transparent",
//   border: "1px solid #ccc",
//   color: "#fff",
//   padding: "5px 10px",
//   cursor: "pointer"
// };

// export default Layout;
