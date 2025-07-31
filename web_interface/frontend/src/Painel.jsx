import React, { useEffect, useState } from "react";
import api from "./api";
import CalendarioPnL from "./CalendarioPnL";
import "./index.css";

function Painel() {
  const [saldo, setSaldo] = useState(0);
  const [pnl, setPnl] = useState(0);
  const [ordens, setOrdens] = useState([]);

  const [filtroData, setFiltroData] = useState("");
  const [filtroAtivo, setFiltroAtivo] = useState("");
  const [filtroTipo, setFiltroTipo] = useState("");
  const [filtroRobo, setFiltroRobo] = useState("");

  const [pagina, setPagina] = useState(1);
  const porPagina = 10;

  const [ordenarPor, setOrdenarPor] = useState("timestamp");
  const [ordemCrescente, setOrdemCrescente] = useState(false);

  useEffect(() => {
    api.get("/saldo").then((r) => setSaldo(r.data.saldo));
    api.get("/pnl").then((r) => setPnl(r.data.pnl));
    api.get("/ordens").then((r) => setOrdens(r.data));
  }, []);

  const handleOrdenar = (campo) => {
    if (ordenarPor === campo) {
      setOrdemCrescente(!ordemCrescente);
    } else {
      setOrdenarPor(campo);
      setOrdemCrescente(true);
    }
  };

  const ordensFiltradas = ordens
    .filter((o) => (filtroData ? o.timestamp.startsWith(filtroData) : true))
    .filter((o) => (filtroAtivo ? o.ativo.toLowerCase().includes(filtroAtivo.toLowerCase()) : true))
    .filter((o) => (filtroTipo ? o.tipo.toLowerCase() === filtroTipo.toLowerCase() : true))
    .filter((o) => (filtroRobo ? (o.nome_robo || "default").toLowerCase().includes(filtroRobo.toLowerCase()) : true))
    .sort((a, b) => {
      const valA = a[ordenarPor];
      const valB = b[ordenarPor];
      if (valA < valB) return ordemCrescente ? -1 : 1;
      if (valA > valB) return ordemCrescente ? 1 : -1;
      return 0;
    });

  const totalPaginas = Math.ceil(ordensFiltradas.length / porPagina);
  const ordensPaginadas = ordensFiltradas
    .slice()
    .reverse()
    .slice((pagina - 1) * porPagina, pagina * porPagina);

  return (
    <div className="painel-container">
      <h2>📊 Painel</h2>
      <p>💰 Saldo: <strong>R$ {saldo.toLocaleString("pt-BR", { minimumFractionDigits: 2 })}</strong></p>
      <p style={{ color: pnl >= 0 ? "lightgreen" : "salmon" }}>
        📈 PnL do dia: <strong>R$ {pnl.toLocaleString("pt-BR", { minimumFractionDigits: 2 })}</strong>
      </p>

      <div className="calendario-tabela">
        <div className="calendario-box">
          <CalendarioPnL onSelectDate={(data) => {
            setFiltroData(data);
            setPagina(1);
          }} />
        </div>

        <div className="tabela-box">
          <h3>📃 Ordens</h3>

          <div className="filtros">
            <div>
              <label>🏷️ Ativo: </label>
              <input
                type="text"
                value={filtroAtivo}
                onChange={(e) => {
                  setFiltroAtivo(e.target.value);
                  setPagina(1);
                }}
              />
            </div>
            <div>
              <label>📌 Tipo: </label>
              <select
                value={filtroTipo}
                onChange={(e) => {
                  setFiltroTipo(e.target.value);
                  setPagina(1);
                }}
              >
                <option value="">Todos</option>
                <option value="compra">Compra</option>
                <option value="venda">Venda</option>
              </select>
            </div>
            <div>
              <label>🤖 Robô: </label>
              <input
                type="text"
                value={filtroRobo}
                onChange={e => {
                  setFiltroRobo(e.target.value);
                  setPagina(1);
                }}
                placeholder="Nome do robô"
              />
            </div>
          </div>

          <table className="ordens-table">
            <thead>
              <tr>
                <th>⏰ Data/Hora</th>
                <th>🤖 Robô</th>
                <th onClick={() => handleOrdenar("ativo")} style={{ cursor: "pointer" }}>
                  📦 Ativo {ordenarPor === "ativo" ? (ordemCrescente ? "⬆️" : "⬇️") : ""}
                </th>
                <th onClick={() => handleOrdenar("tipo")} style={{ cursor: "pointer" }}>
                  🔁 Tipo {ordenarPor === "tipo" ? (ordemCrescente ? "⬆️" : "⬇️") : ""}
                </th>
                <th>💲 Preço</th>
              </tr>
            </thead>
            <tbody>
              {ordensPaginadas.map((o, i) => (
                <tr key={i}>
                  <td>{new Date(o.timestamp).toLocaleString("pt-BR")}</td>
                  <td>{o.nome_robo || "default"}</td>
                  <td>{o.ativo}</td>
                  <td>{o.tipo.toUpperCase()}</td>
                  <td>R$ {o.preco.toLocaleString("pt-BR", { minimumFractionDigits: 2 })}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <div>
            <button disabled={pagina === 1} onClick={() => setPagina(p => p - 1)}>⬅ Anterior</button>
            <span style={{ margin: "0 10px" }}>Página {pagina} de {totalPaginas}</span>
            <button disabled={pagina === totalPaginas} onClick={() => setPagina(p => p + 1)}>Próxima ➡</button>
          </div>
        </div>
      </div>
    </div>
  );
}

export default Painel;


// import React, { useEffect, useState } from "react";
// import api from "./api";
// import CalendarioPnL from "./CalendarioPnL";
// import "./index.css";

// function Painel() {
//   const [saldo, setSaldo] = useState(0);
//   const [pnl, setPnl] = useState(0);
//   const [ordens, setOrdens] = useState([]);

//   const [filtroData, setFiltroData] = useState("");
//   const [filtroAtivo, setFiltroAtivo] = useState("");
//   const [filtroTipo, setFiltroTipo] = useState("");

//   const [pagina, setPagina] = useState(1);
//   const porPagina = 10;

//   const [ordenarPor, setOrdenarPor] = useState("timestamp");
//   const [ordemCrescente, setOrdemCrescente] = useState(false);

//   useEffect(() => {
//     api.get("/saldo").then((r) => setSaldo(r.data.saldo));
//     api.get("/pnl").then((r) => setPnl(r.data.pnl));
//     api.get("/ordens").then((r) => setOrdens(r.data));
//   }, []);

//   const handleOrdenar = (campo) => {
//     if (ordenarPor === campo) {
//       setOrdemCrescente(!ordemCrescente);
//     } else {
//       setOrdenarPor(campo);
//       setOrdemCrescente(true);
//     }
//   };

//   const ordensFiltradas = ordens
//     .filter((o) => (filtroData ? o.timestamp.startsWith(filtroData) : true))
//     .filter((o) => (filtroAtivo ? o.ativo.toLowerCase().includes(filtroAtivo.toLowerCase()) : true))
//     .filter((o) => (filtroTipo ? o.tipo.toLowerCase() === filtroTipo.toLowerCase() : true))
//     .sort((a, b) => {
//       const valA = a[ordenarPor];
//       const valB = b[ordenarPor];
//       if (valA < valB) return ordemCrescente ? -1 : 1;
//       if (valA > valB) return ordemCrescente ? 1 : -1;
//       return 0;
//     });

//   const totalPaginas = Math.ceil(ordensFiltradas.length / porPagina);
//   const ordensPaginadas = ordensFiltradas
//     .slice()
//     .reverse()
//     .slice((pagina - 1) * porPagina, pagina * porPagina);

//   return (
//     <div className="painel-container">
//       <h2>📊 Painel</h2>
//       <p>💰 Saldo: <strong>R$ {saldo.toLocaleString("pt-BR", { minimumFractionDigits: 2 })}</strong></p>
//       <p style={{ color: pnl >= 0 ? "lightgreen" : "salmon" }}>
//         📈 PnL do dia: <strong>R$ {pnl.toLocaleString("pt-BR", { minimumFractionDigits: 2 })}</strong>
//       </p>

//       <div className="calendario-tabela">
//         <div className="calendario-box">
//           <CalendarioPnL onSelectDate={(data) => {
//             setFiltroData(data);
//             setPagina(1);
//           }} />
//         </div>

//         <div className="tabela-box">
//           <h3>📃 Ordens</h3>

//           <div className="filtros">
//             <div>
//               <label>🏷️ Ativo: </label>
//               <input
//                 type="text"
//                 value={filtroAtivo}
//                 onChange={(e) => {
//                   setFiltroAtivo(e.target.value);
//                   setPagina(1);
//                 }}
//               />
//             </div>
//             <div>
//               <label>📌 Tipo: </label>
//               <select
//                 value={filtroTipo}
//                 onChange={(e) => {
//                   setFiltroTipo(e.target.value);
//                   setPagina(1);
//                 }}
//               >
//                 <option value="">Todos</option>
//                 <option value="compra">Compra</option>
//                 <option value="venda">Venda</option>
//               </select>
//             </div>
//           </div>

//           <table className="ordens-table">
//             <thead>
//               <tr>
//                 <th>⏰ Data/Hora</th>
//                 <th onClick={() => handleOrdenar("ativo")} style={{ cursor: "pointer" }}>
//                   📦 Ativo {ordenarPor === "ativo" ? (ordemCrescente ? "⬆️" : "⬇️") : ""}
//                 </th>
//                 <th onClick={() => handleOrdenar("tipo")} style={{ cursor: "pointer" }}>
//                   🔁 Tipo {ordenarPor === "tipo" ? (ordemCrescente ? "⬆️" : "⬇️") : ""}
//                 </th>
//                 <th>💲 Preço</th>
//               </tr>
//             </thead>
//             <tbody>
//               {ordensPaginadas.map((o, i) => (
//                 <tr key={i}>
//                   <td>{new Date(o.timestamp).toLocaleString("pt-BR")}</td>
//                   <td>{o.ativo}</td>
//                   <td>{o.tipo.toUpperCase()}</td>
//                   <td>R$ {o.preco.toLocaleString("pt-BR", { minimumFractionDigits: 2 })}</td>
//                 </tr>
//               ))}
//             </tbody>
//           </table>

//           <div>
//             <button disabled={pagina === 1} onClick={() => setPagina(p => p - 1)}>⬅ Anterior</button>
//             <span style={{ margin: "0 10px" }}>Página {pagina} de {totalPaginas}</span>
//             <button disabled={pagina === totalPaginas} onClick={() => setPagina(p => p + 1)}>Próxima ➡</button>
//           </div>
//         </div>
//       </div>
//     </div>
//   );
// }

// export default Painel;