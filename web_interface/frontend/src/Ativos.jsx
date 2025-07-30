import React, { useEffect, useState } from "react";
import api from "./api";

function Ativos() {
  const [novo, setNovo] = useState({ simbolo: "", valor_ponto: "", limite_lucro: "", limite_perda: "" });
  const [atuais, setAtuais] = useState([]);

  const carregarAtivos = () => {
    api.get("/ativos").then((r) => setAtuais(r.data));
  };

  const adicionar = () => {
    const payload = [{
      simbolo: novo.simbolo.toUpperCase(),
      valor_ponto: parseFloat(novo.valor_ponto),
      limite_lucro: parseFloat(novo.limite_lucro),
      limite_perda: parseFloat(novo.limite_perda),
    }];
    api.post("/ativos", payload).then(() => {
      setNovo({ simbolo: "", valor_ponto: "", limite_lucro: "", limite_perda: "" });
      carregarAtivos();
    });
  };

  const salvarTodos = () => {
    const payload = atuais.map((a) => ({
      ...a,
      simbolo: a.simbolo.toUpperCase(),
      valor_ponto: parseFloat(a.valor_ponto),
      limite_lucro: parseFloat(a.limite_lucro),
      limite_perda: parseFloat(a.limite_perda),
    }));
    api.post("/ativos", payload).then(() => alert("Ativos atualizados com sucesso!"));
  };

  const remover = (indice) => {
    const removido = atuais[indice];
    if (window.confirm(`Deseja remover o ativo ${removido.simbolo}?`)) {
      api.post("/ativos/remover", { simbolo: removido.simbolo }).then(() => carregarAtivos());
    }
  };

  useEffect(() => {
    carregarAtivos();
  }, []);

  return (
    <div style={{ padding: 20 }}>
      <h2>⚙️ Configurar Ativos</h2>

      <h3>➕ Novo ativo</h3>
      <div style={{ display: "flex", gap: 8, marginBottom: 10 }}>
        <div>
          <label>Símbolo</label><br />
          <input value={novo.simbolo} onChange={e => setNovo({ ...novo, simbolo: e.target.value })} />
        </div>
        <div>
          <label>Valor ponto</label><br />
          <input value={novo.valor_ponto} onChange={e => setNovo({ ...novo, valor_ponto: e.target.value })} />
        </div>
        <div>
          <label>Limite lucro</label><br />
          <input value={novo.limite_lucro} onChange={e => setNovo({ ...novo, limite_lucro: e.target.value })} />
        </div>
        <div>
          <label>Limite perda</label><br />
          <input value={novo.limite_perda} onChange={e => setNovo({ ...novo, limite_perda: e.target.value })} />
        </div>
        <div>
          <br />
          <button onClick={adicionar}>Adicionar</button>
        </div>
      </div>

      <h3>🎯 Ativos configurados</h3>
      <table>
        <thead>
          <tr>
            <th>Símbolo</th>
            <th>Valor ponto</th>
            <th>Limite lucro</th>
            <th>Limite perda</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {atuais.map((a, i) => (
            <tr key={i}>
              <td><input value={a.simbolo} onChange={e => {
                const copia = [...atuais];
                copia[i].simbolo = e.target.value;
                setAtuais(copia);
              }} /></td>
              <td><input value={a.valor_ponto} onChange={e => {
                const copia = [...atuais];
                copia[i].valor_ponto = e.target.value;
                setAtuais(copia);
              }} /></td>
              <td><input value={a.limite_lucro} onChange={e => {
                const copia = [...atuais];
                copia[i].limite_lucro = e.target.value;
                setAtuais(copia);
              }} /></td>
              <td><input value={a.limite_perda} onChange={e => {
                const copia = [...atuais];
                copia[i].limite_perda = e.target.value;
                setAtuais(copia);
              }} /></td>
              <td><button onClick={() => remover(i)}>🗑️</button></td>
            </tr>
          ))}
        </tbody>
      </table>

      <br />
      <button onClick={salvarTodos}>💾 Salvar todos</button>
    </div>
  );
}

export default Ativos;


// import React, { useEffect, useState } from "react";
// import api from "./api";

// function Ativos() {
//   const [novo, setNovo] = useState({ simbolo: "", valor_ponto: "", limite_lucro: "", limite_perda: "" });
//   const [atuais, setAtuais] = useState([]);

//   const carregarAtivos = () => {
//     api.get("/ativos").then((r) => setAtuais(r.data.ativos));
//   };

//   const adicionar = () => {
//     const payload = {
//       simbolos: [novo.simbolo.toUpperCase()],
//       valor_ponto: parseFloat(novo.valor_ponto),
//       limite_lucro: parseFloat(novo.limite_lucro),
//       limite_perda: parseFloat(novo.limite_perda),
//     };
//     api.post("/ativos", payload).then(() => {
//       setNovo({ simbolo: "", valor_ponto: "", limite_lucro: "", limite_perda: "" });
//       carregarAtivos();
//     });
//   };

//   const salvarTodos = () => {
//     api.post("/ativos/atualizar", { ativos: atuais }).then(() => alert("Ativos atualizados com sucesso!"));
//   };

//   const remover = (indice) => {
//     const removido = atuais[indice];
//     if (window.confirm(`Deseja remover o ativo ${removido.simbolo}?`)) {
//       api.post("/ativos/remover", { simbolo: removido.simbolo }).then(() => carregarAtivos());
//     }
//   };

//   useEffect(() => {
//     carregarAtivos();
//   }, []);

//   return (
//     <div style={{ padding: 20 }}>
//       <h2>⚙️ Configurar Ativos</h2>

//       <h3>➕ Novo ativo</h3>
//       <div style={{ display: "flex", gap: 8, marginBottom: 10 }}>
//         <div>
//           <label>Símbolo</label><br />
//           <input value={novo.simbolo} onChange={e => setNovo({ ...novo, simbolo: e.target.value })} />
//         </div>
//         <div>
//           <label>Valor ponto</label><br />
//           <input value={novo.valor_ponto} onChange={e => setNovo({ ...novo, valor_ponto: e.target.value })} />
//         </div>
//         <div>
//           <label>Limite lucro</label><br />
//           <input value={novo.limite_lucro} onChange={e => setNovo({ ...novo, limite_lucro: e.target.value })} />
//         </div>
//         <div>
//           <label>Limite perda</label><br />
//           <input value={novo.limite_perda} onChange={e => setNovo({ ...novo, limite_perda: e.target.value })} />
//         </div>
//         <div>
//           <br />
//           <button onClick={adicionar}>Adicionar</button>
//         </div>
//       </div>

//       <h3>🎯 Ativos configurados</h3>
//       <table>
//         <thead>
//           <tr>
//             <th>Símbolo</th>
//             <th>Valor ponto</th>
//             <th>Limite lucro</th>
//             <th>Limite perda</th>
//             <th></th>
//           </tr>
//         </thead>
//         <tbody>
//           {atuais.map((a, i) => (
//             <tr key={i}>
//               <td><input value={a.simbolo} onChange={e => {
//                 const copia = [...atuais];
//                 copia[i].simbolo = e.target.value;
//                 setAtuais(copia);
//               }} /></td>
//               <td><input value={a.valor_ponto} onChange={e => {
//                 const copia = [...atuais];
//                 copia[i].valor_ponto = e.target.value;
//                 setAtuais(copia);
//               }} /></td>
//               <td><input value={a.limite_lucro} onChange={e => {
//                 const copia = [...atuais];
//                 copia[i].limite_lucro = e.target.value;
//                 setAtuais(copia);
//               }} /></td>
//               <td><input value={a.limite_perda} onChange={e => {
//                 const copia = [...atuais];
//                 copia[i].limite_perda = e.target.value;
//                 setAtuais(copia);
//               }} /></td>
//               <td><button onClick={() => remover(i)}>🗑️</button></td>
//             </tr>
//           ))}
//         </tbody>
//       </table>

//       <br />
//       <button onClick={salvarTodos}>💾 Salvar todos</button>
//     </div>
//   );
// }

// export default Ativos;


// import React, { useEffect, useState } from "react";
// import api from "./api";

// function Ativos() {
//   const [ativos, setAtivos] = useState([]);
//   const [novoAtivo, setNovoAtivo] = useState({
//     simbolo: "",
//     valor_ponto: 0,
//     limite_lucro: 0,
//     limite_perda: 0,
//   });

//   const carregarAtivos = () => {
//     api.get("/ativos").then((r) => setAtivos(r.data));
//   };

//   const adicionarAtivo = () => {
//     if (!novoAtivo.simbolo) return;
//     setAtivos([...ativos, { ...novoAtivo, simbolo: novoAtivo.simbolo.toUpperCase() }]);
//     setNovoAtivo({ simbolo: "", valor_ponto: 0, limite_lucro: 0, limite_perda: 0 });
//   };

//   const atualizarCampo = (index, campo, valor) => {
//     const novos = [...ativos];
//     novos[index][campo] = campo === "simbolo" ? valor.toUpperCase() : parseFloat(valor);
//     setAtivos(novos);
//   };

//   const salvar = () => {
//     api.post("/ativos", ativos).then(() => {
//       alert("✅ Ativos salvos com sucesso!");
//       carregarAtivos();
//     });
//   };

//   useEffect(() => {
//     carregarAtivos();
//   }, []);

//   return (
//     <div style={{ padding: 20 }}>
//       <h2>⚙️ Configurar Ativos</h2>

//       <h3>➕ Novo ativo</h3>
//       <div style={{ marginBottom: 10 }}>
//         <input
//           placeholder="Símbolo"
//           value={novoAtivo.simbolo}
//           onChange={(e) => setNovoAtivo({ ...novoAtivo, simbolo: e.target.value })}
//         />
//         <input
//           type="number"
//           placeholder="Valor ponto"
//           value={novoAtivo.valor_ponto}
//           onChange={(e) => setNovoAtivo({ ...novoAtivo, valor_ponto: parseFloat(e.target.value) })}
//         />
//         <input
//           type="number"
//           placeholder="Limite lucro"
//           value={novoAtivo.limite_lucro}
//           onChange={(e) => setNovoAtivo({ ...novoAtivo, limite_lucro: parseFloat(e.target.value) })}
//         />
//         <input
//           type="number"
//           placeholder="Limite perda"
//           value={novoAtivo.limite_perda}
//           onChange={(e) => setNovoAtivo({ ...novoAtivo, limite_perda: parseFloat(e.target.value) })}
//         />
//         <button onClick={adicionarAtivo}>Adicionar</button>
//       </div>

//       <h3>🎯 Ativos configurados</h3>
//       <table border="1" cellPadding="5">
//         <thead>
//           <tr>
//             <th>Símbolo</th>
//             <th>Valor ponto</th>
//             <th>Limite lucro</th>
//             <th>Limite perda</th>
//           </tr>
//         </thead>
//         <tbody>
//           {ativos.map((a, i) => (
//             <tr key={i}>
//               <td>
//                 <input
//                   value={a.simbolo}
//                   onChange={(e) => atualizarCampo(i, "simbolo", e.target.value)}
//                 />
//               </td>
//               <td>
//                 <input
//                   type="number"
//                   value={a.valor_ponto}
//                   onChange={(e) => atualizarCampo(i, "valor_ponto", e.target.value)}
//                 />
//               </td>
//               <td>
//                 <input
//                   type="number"
//                   value={a.limite_lucro}
//                   onChange={(e) => atualizarCampo(i, "limite_lucro", e.target.value)}
//                 />
//               </td>
//               <td>
//                 <input
//                   type="number"
//                   value={a.limite_perda}
//                   onChange={(e) => atualizarCampo(i, "limite_perda", e.target.value)}
//                 />
//               </td>
//             </tr>
//           ))}
//         </tbody>
//       </table>

//       <button onClick={salvar} style={{ marginTop: 15 }}>💾 Salvar todos</button>
//     </div>
//   );
// }

// export default Ativos;

