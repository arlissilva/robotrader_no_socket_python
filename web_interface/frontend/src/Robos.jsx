import React, { useEffect, useState } from "react";
import api from "./api";

function Robos() {
  const [robos, setRobos] = useState([]);
  const [novoNome, setNovoNome] = useState("");
  const [novaDescricao, setNovaDescricao] = useState("");
  const [editandoId, setEditandoId] = useState(null);
  const [edição, setEdição] = useState({}); // { [id]: { nome, descricao } }
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    carregarRobos();
  }, []);

  const carregarRobos = async () => {
    setLoading(true);
    try {
      const res = await api.get("/robos");
      setRobos(res.data);
    } catch (err) {
      alert("Erro ao carregar robôs");
    } finally {
      setLoading(false);
    }
  };

  const criarRobo = async (e) => {
    e.preventDefault();
    if (!novoNome.trim()) {
      alert("Nome é obrigatório");
      return;
    }
    try {
      await api.post("/robos", {
        nome: novoNome.trim(),
        descricao: novaDescricao.trim() || null,
      });
      setNovoNome("");
      setNovaDescricao("");
      await carregarRobos();
    } catch (err) {
      alert("Erro ao criar robô: " + (err?.response?.data?.detail || err.message));
    }
  };

  const iniciarEdicao = (robo) => {
    setEditandoId(robo.id);
    setEdição((prev) => ({
      ...prev,
      [robo.id]: {
        nome: robo.nome,
        descricao: robo.descricao || "",
      },
    }));
  };

  const salvarEdicao = async (id) => {
    const { nome, descricao } = edição[id] || {};
    if (!nome || !nome.trim()) {
      alert("Nome é obrigatório");
      return;
    }
    try {
      await api.put(`/robos/${id}`, {
        nome: nome.trim(),
        descricao: descricao.trim() || null,
        ativo: robos.find((r) => r.id === id)?.ativo ?? true,
      });
      setEditandoId(null);
      await carregarRobos();
    } catch (err) {
      alert("Erro ao editar robô: " + (err?.response?.data?.detail || err.message));
    }
  };

  const toggleAtivo = async (robo) => {
    try {
      await api.put(`/robos/${robo.id}`, {
        nome: robo.nome,
        descricao: robo.descricao || null,
        ativo: !robo.ativo,
      });
      await carregarRobos();
    } catch (err) {
      alert("Erro ao alterar status");
    }
  };

  const excluirRobo = async (id) => {
    if (!window.confirm("Tem certeza que deseja excluir este robô?")) return;
    try {
      await api.delete(`/robos/${id}`);
      await carregarRobos();
    } catch (err) {
      alert("Erro ao excluir robô");
    }
  };

  return (
    <div className="robos-container">
      <h2>🤖 Gerenciar Robôs</h2>

      <form onSubmit={criarRobo} style={{ marginBottom: 20, display: "flex", gap: 8, flexWrap: "wrap" }}>
        <input
          type="text"
          placeholder="Nome do novo robô"
          value={novoNome}
          onChange={(e) => setNovoNome(e.target.value)}
          required
          style={{ flex: "1 1 200px" }}
        />
        <input
          type="text"
          placeholder="Descrição (opcional)"
          value={novaDescricao}
          onChange={(e) => setNovaDescricao(e.target.value)}
          style={{ flex: "1 1 300px" }}
        />
        <button type="submit">+ Criar Robô</button>
      </form>

      {loading ? (
        <p>Carregando robôs...</p>
      ) : (
        <table className="robos-table" style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr>
              <th>ID</th>
              <th>Nome</th>
              <th>Descrição</th>
              <th>Status</th>
              <th>Criado em</th>
              <th>Atualizado em</th>
              <th>Ações</th>
            </tr>
          </thead>
          <tbody>
            {robos.map((robo) => (
              <tr key={robo.id}>
                <td>{robo.id}</td>
                <td>
                  {editandoId === robo.id ? (
                    <input
                      value={edição[robo.id]?.nome || ""}
                      onChange={(e) =>
                        setEdição((prev) => ({
                          ...prev,
                          [robo.id]: { ...prev[robo.id], nome: e.target.value },
                        }))
                      }
                    />
                  ) : (
                    robo.nome
                  )}
                </td>
                <td>
                  {editandoId === robo.id ? (
                    <input
                      value={edição[robo.id]?.descricao || ""}
                      onChange={(e) =>
                        setEdição((prev) => ({
                          ...prev,
                          [robo.id]: { ...prev[robo.id], descricao: e.target.value },
                        }))
                      }
                    />
                  ) : (
                    robo.descricao
                  )}
                </td>
                <td>
                  <button
                    onClick={() => toggleAtivo(robo)}
                    style={{
                      background: robo.ativo ? "lightgreen" : "salmon",
                      border: "none",
                      padding: "5px 10px",
                      borderRadius: 5,
                      cursor: "pointer",
                    }}
                  >
                    {robo.ativo ? "Ativo" : "Inativo"}
                  </button>
                </td>
                <td>{robo.criado_em ? new Date(robo.criado_em).toLocaleString("pt-BR") : "-"}</td>
                <td>{robo.atualizado_em ? new Date(robo.atualizado_em).toLocaleString("pt-BR") : "-"}</td>
                <td>
                  {editandoId === robo.id ? (
                    <>
                      <button onClick={() => salvarEdicao(robo.id)}>Salvar</button>
                      <button onClick={() => setEditandoId(null)}>Cancelar</button>
                    </>
                  ) : (
                    <>
                      <button onClick={() => iniciarEdicao(robo)}>Editar</button>
                      <button onClick={() => excluirRobo(robo.id)} style={{ color: "red" }}>
                        Excluir
                      </button>
                    </>
                  )}
                </td>
              </tr>
            ))}
            {robos.length === 0 && (
              <tr>
                <td colSpan={7} style={{ textAlign: "center" }}>
                  Nenhum robô cadastrado.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      )}
    </div>
  );
}

export default Robos;


// import React, { useEffect, useState } from "react";
// import api from "./api";

// function Robos() {
//   const [robos, setRobos] = useState([]);
//   const [novoNome, setNovoNome] = useState("");
//   const [novaDescricao, setNovaDescricao] = useState("");
//   const [editando, setEditando] = useState(null); // id do robô em edição
//   const [editNome, setEditNome] = useState("");
//   const [editDescricao, setEditDescricao] = useState("");

//   // Carregar robôs do backend
//   useEffect(() => {
//     carregarRobos();
//   }, []);

//   const carregarRobos = async () => {
//     try {
//       const res = await api.get("/robos");
//       setRobos(res.data);
//     } catch (err) {
//       alert("Erro ao carregar robôs");
//     }
//   };

//   // Criar novo robô
//   const criarRobo = async (e) => {
//     e.preventDefault();
//     if (!novoNome.trim()) {
//       alert("Nome é obrigatório");
//       return;
//     }
//     try {
//       await api.post("/robos", {
//         nome: novoNome,
//         descricao: novaDescricao,
//       });
//       setNovoNome("");
//       setNovaDescricao("");
//       carregarRobos();
//     } catch (err) {
//       alert("Erro ao criar robô: " + (err?.response?.data?.detail || err.message));
//     }
//   };

//   // Editar robô
//   const iniciarEdicao = (robo) => {
//     setEditando(robo.id);
//     setEditNome(robo.nome);
//     setEditDescricao(robo.descricao || "");
//   };

//   const salvarEdicao = async (id) => {
//     try {
//       await api.put(`/robos/${id}`, {
//         nome: editNome,
//         descricao: editDescricao,
//       });
//       setEditando(null);
//       carregarRobos();
//     } catch (err) {
//       alert("Erro ao editar robô");
//     }
//   };

//   // Ativar/desativar robô
//   const toggleAtivo = async (robo) => {
//     try {
//       await api.put(`/robos/${robo.id}`, {
//         nome: robo.nome,
//         descricao: robo.descricao,
//         ativo: !robo.ativo,
//       });
//       carregarRobos();
//     } catch (err) {
//       alert("Erro ao alterar status");
//     }
//   };

//   // Excluir robô
//   const excluirRobo = async (id) => {
//     if (!window.confirm("Tem certeza que deseja excluir este robô?")) return;
//     try {
//       await api.delete(`/robos/${id}`);
//       carregarRobos();
//     } catch (err) {
//       alert("Erro ao excluir robô");
//     }
//   };

//   return (
//     <div className="robos-container">
//       <h2>🤖 Gerenciar Robôs</h2>
//       <form onSubmit={criarRobo} style={{ marginBottom: 20 }}>
//         <input
//           type="text"
//           placeholder="Nome do novo robô"
//           value={novoNome}
//           onChange={(e) => setNovoNome(e.target.value)}
//           required
//           style={{ marginRight: 8 }}
//         />
//         <input
//           type="text"
//           placeholder="Descrição (opcional)"
//           value={novaDescricao}
//           onChange={(e) => setNovaDescricao(e.target.value)}
//           style={{ marginRight: 8, width: 250 }}
//         />
//         <button type="submit">+ Criar Robô</button>
//       </form>

//       <table className="robos-table" style={{ width: "100%" }}>
//         <thead>
//           <tr>
//             <th>ID</th>
//             <th>Nome</th>
//             <th>Descrição</th>
//             <th>Status</th>
//             <th>Criado em</th>
//             <th>Ações</th>
//           </tr>
//         </thead>
//         <tbody>
//           {robos.map((robo) => (
//             <tr key={robo.id}>
//               <td>{robo.id}</td>
//               <td>
//                 {editando === robo.id ? (
//                   <input
//                     value={editNome}
//                     onChange={(e) => setEditNome(e.target.value)}
//                   />
//                 ) : (
//                   robo.nome
//                 )}
//               </td>
//               <td>
//                 {editando === robo.id ? (
//                   <input
//                     value={editDescricao}
//                     onChange={(e) => setEditDescricao(e.target.value)}
//                   />
//                 ) : (
//                   robo.descricao
//                 )}
//               </td>
//               <td>
//                 <button onClick={() => toggleAtivo(robo)} style={{
//                   background: robo.ativo ? "lightgreen" : "salmon",
//                   border: "none", padding: "5px 10px", borderRadius: 5
//                 }}>
//                   {robo.ativo ? "Ativo" : "Inativo"}
//                 </button>
//               </td>
//               <td>{new Date(robo.created_at).toLocaleString("pt-BR")}</td>
//               <td>
//                 {editando === robo.id ? (
//                   <>
//                     <button onClick={() => salvarEdicao(robo.id)}>Salvar</button>
//                     <button onClick={() => setEditando(null)}>Cancelar</button>
//                   </>
//                 ) : (
//                   <>
//                     <button onClick={() => iniciarEdicao(robo)}>Editar</button>
//                     <button onClick={() => excluirRobo(robo.id)} style={{ color: "red" }}>Excluir</button>
//                   </>
//                 )}
//               </td>
//             </tr>
//           ))}
//           {robos.length === 0 && (
//             <tr>
//               <td colSpan={6} style={{ textAlign: "center" }}>Nenhum robô cadastrado.</td>
//             </tr>
//           )}
//         </tbody>
//       </table>
//     </div>
//   );
// }

// export default Robos;
