import React, { useEffect, useState } from "react";
import api from "./api";

function Robos() {
  const [robos, setRobos] = useState([]);
  const [parametros, setParametros] = useState([]);
  const [editandoId, setEditandoId] = useState(null);
  const [editNome, setEditNome] = useState("");
  const [editDescricao, setEditDescricao] = useState("");
  const [criando, setCriando] = useState({ nome: "", descricao: "" });
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    carregarTudo();
  }, []);

  const carregarTudo = async () => {
    setLoading(true);
    await Promise.all([carregarRobos(), carregarParametros()]);
    setLoading(false);
  };

  const carregarRobos = async () => {
    try {
      const res = await api.get("/robos");
      setRobos(res.data);
    } catch (err) {
      console.error(err);
      alert("Erro ao carregar robôs");
    }
  };

  const carregarParametros = async () => {
    try {
      const res = await api.get("/parametros_ia");
      setParametros(res.data);
    } catch (err) {
      console.warn("Não foi possível carregar parâmetros IA", err);
    }
  };

  const criarRobo = async (e) => {
    e.preventDefault();
    if (!criando.nome.trim()) {
      alert("Nome é obrigatório");
      return;
    }
    try {
      await api.post("/robos", {
        nome: criando.nome,
        descricao: criando.descricao,
        ativo: true,
      });
      setCriando({ nome: "", descricao: "" });
      carregarRobos();
    } catch (err) {
      console.error(err);
      alert("Erro ao criar robô: " + (err?.response?.data?.detail || err.message));
    }
  };

  const iniciarEdicao = (robo) => {
    setEditandoId(robo.id);
    setEditNome(robo.nome);
    setEditDescricao(robo.descricao || "");
  };

  const salvarEdicao = async (id) => {
    try {
      await api.put(`/robos/${id}`, {
        nome: editNome,
        descricao: editDescricao,
        ativo: robos.find(r => r.id === id)?.ativo,
      });
      setEditandoId(null);
      carregarRobos();
    } catch (err) {
      console.error(err);
      alert("Erro ao salvar edição");
    }
  };

  const toggleAtivo = async (robo) => {
    try {
      await api.put(`/robos/${robo.id}`, {
        nome: robo.nome,
        descricao: robo.descricao,
        ativo: !robo.ativo,
      });
      carregarRobos();
    } catch (err) {
      console.error(err);
      alert("Erro ao alterar status");
    }
  };

  const excluirRobo = async (id) => {
    if (!window.confirm("Tem certeza que deseja excluir este robô?")) return;
    try {
      await api.delete(`/robos/${id}`);
      carregarRobos();
    } catch (err) {
      console.error(err);
      alert("Erro ao excluir robô");
    }
  };

  const pacoteDefault = parametros.find(p => p.is_default) || null;

  return (
    <div className="robos-page">
      <h2>🤖 Gerenciar Robôs</h2>

      <form onSubmit={criarRobo} className="novo-robo-form">
        <div className="form-row">
          <input
            type="text"
            placeholder="Nome do novo robô"
            value={criando.nome}
            onChange={(e) => setCriando(c => ({ ...c, nome: e.target.value }))}
            required
          />
          <input
            type="text"
            placeholder="Descrição (opcional)"
            value={criando.descricao}
            onChange={(e) => setCriando(c => ({ ...c, descricao: e.target.value }))}
          />
          <button type="submit">+ Criar Robô</button>
        </div>
      </form>

      {loading && <div>Carregando...</div>}

      <div className="grid-robos">
        {robos.map((robo) => (
          <div className="card-robo" key={robo.id}>
            <div className="card-header">
              {editandoId === robo.id ? (
                <div className="edit-fields">
                  <input
                    value={editNome}
                    onChange={(e) => setEditNome(e.target.value)}
                    placeholder="Nome"
                  />
                  <input
                    value={editDescricao}
                    onChange={(e) => setEditDescricao(e.target.value)}
                    placeholder="Descrição"
                  />
                </div>
              ) : (
                <>
                  <h3>{robo.nome}</h3>
                  <p className="descricao">{robo.descricao || "— sem descrição —"}</p>
                </>
              )}
            </div>

            <div className="card-body">
              <div className="status-row">
                <span>Status:</span>
                <button
                  className={`status-btn ${robo.ativo ? "ativo" : "inativo"}`}
                  onClick={() => toggleAtivo(robo)}
                >
                  {robo.ativo ? "Ativo" : "Inativo"}
                </button>
              </div>

              <div className="meta">
                <div>
                  <strong>Criado:</strong>{" "}
                  {robo.created_at
                    ? new Date(robo.created_at).toLocaleString("pt-BR")
                    : "-"}
                </div>
                <div>
                  <strong>Atualizado:</strong>{" "}
                  {robo.updated_at
                    ? new Date(robo.updated_at).toLocaleString("pt-BR")
                    : "-"}
                </div>
              </div>

              <div className="parametros-ia">
                <strong>Parâmetros IA padrão:</strong>
                {pacoteDefault ? (
                  <div className="pacote-info">
                    <div>{pacoteDefault.nome}</div>
                    <div className="small">{pacoteDefault.descricao}</div>
                  </div>
                ) : (
                  <div>Não encontrado</div>
                )}
              </div>
            </div>

            <div className="card-footer">
              {editandoId === robo.id ? (
                <>
                  <button onClick={() => salvarEdicao(robo.id)}>Salvar</button>
                  <button onClick={() => setEditandoId(null)}>Cancelar</button>
                </>
              ) : (
                <>
                  <button onClick={() => iniciarEdicao(robo)}>Editar</button>
                  <button onClick={() => excluirRobo(robo.id)} className="danger">
                    Excluir
                  </button>
                </>
              )}
            </div>
          </div>
        ))}
        {robos.length === 0 && !loading && (
          <div className="nenhum-robo">Nenhum robô cadastrado.</div>
        )}
      </div>
    </div>
  );
}

export default Robos;

// import React, { useEffect, useState } from "react";
// import api from "./api";

// function Robos() {
//   const [robos, setRobos] = useState([]);
//   const [parametros, setParametros] = useState([]);
//   const [editandoId, setEditandoId] = useState(null);
//   const [editNome, setEditNome] = useState("");
//   const [editDescricao, setEditDescricao] = useState("");
//   const [criando, setCriando] = useState({ nome: "", descricao: "" });
//   const [loading, setLoading] = useState(false);

//   useEffect(() => {
//     carregarTudo();
//   }, []);

//   const carregarTudo = async () => {
//     setLoading(true);
//     await Promise.all([carregarRobos(), carregarParametros()]);
//     setLoading(false);
//   };

//   const carregarRobos = async () => {
//     try {
//       const res = await api.get("/robos");
//       setRobos(res.data);
//     } catch (err) {
//       console.error(err);
//       alert("Erro ao carregar robôs");
//     }
//   };

//   const carregarParametros = async () => {
//     try {
//       const res = await api.get("/parametros_ia");
//       setParametros(res.data);
//     } catch (err) {
//       console.warn("Não foi possível carregar parâmetros IA", err);
//     }
//   };

//   const criarRobo = async (e) => {
//     e.preventDefault();
//     if (!criando.nome.trim()) {
//       alert("Nome é obrigatório");
//       return;
//     }
//     try {
//       await api.post("/robos", {
//         nome: criando.nome,
//         descricao: criando.descricao,
//         ativo: true,
//       });
//       setCriando({ nome: "", descricao: "" });
//       carregarRobos();
//     } catch (err) {
//       console.error(err);
//       alert("Erro ao criar robô: " + (err?.response?.data?.detail || err.message));
//     }
//   };

//   const iniciarEdicao = (robo) => {
//     setEditandoId(robo.id);
//     setEditNome(robo.nome);
//     setEditDescricao(robo.descricao || "");
//   };

//   const salvarEdicao = async (id) => {
//     try {
//       await api.put(`/robos/${id}`, {
//         nome: editNome,
//         descricao: editDescricao,
//         ativo: robos.find(r => r.id === id)?.ativo,
//       });
//       setEditandoId(null);
//       carregarRobos();
//     } catch (err) {
//       console.error(err);
//       alert("Erro ao salvar edição");
//     }
//   };

//   const toggleAtivo = async (robo) => {
//     try {
//       await api.put(`/robos/${robo.id}`, {
//         nome: robo.nome,
//         descricao: robo.descricao,
//         ativo: !robo.ativo,
//       });
//       carregarRobos();
//     } catch (err) {
//       console.error(err);
//       alert("Erro ao alterar status");
//     }
//   };

//   const excluirRobo = async (id) => {
//     if (!window.confirm("Tem certeza que deseja excluir este robô?")) return;
//     try {
//       await api.delete(`/robos/${id}`);
//       carregarRobos();
//     } catch (err) {
//       console.error(err);
//       alert("Erro ao excluir robô");
//     }
//   };

//   const pacoteDefault = parametros.find(p => p.is_default) || null;

//   return (
//     <div className="robos-page">
//       <h2>🤖 Gerenciar Robôs</h2>

//       <form onSubmit={criarRobo} className="novo-robo-form">
//         <div className="form-row">
//           <input
//             type="text"
//             placeholder="Nome do novo robô"
//             value={criando.nome}
//             onChange={(e) => setCriando(c => ({ ...c, nome: e.target.value }))}
//             required
//           />
//           <input
//             type="text"
//             placeholder="Descrição (opcional)"
//             value={criando.descricao}
//             onChange={(e) => setCriando(c => ({ ...c, descricao: e.target.value }))}
//           />
//           <button type="submit">+ Criar Robô</button>
//         </div>
//       </form>

//       {loading && <div>Carregando...</div>}

//       <div className="grid-robos">
//         {robos.map((robo) => (
//           <div className="card-robo" key={robo.id}>
//             <div className="card-header">
//               {editandoId === robo.id ? (
//                 <div className="edit-fields">
//                   <input
//                     value={editNome}
//                     onChange={(e) => setEditNome(e.target.value)}
//                     placeholder="Nome"
//                   />
//                   <input
//                     value={editDescricao}
//                     onChange={(e) => setEditDescricao(e.target.value)}
//                     placeholder="Descrição"
//                   />
//                 </div>
//               ) : (
//                 <>
//                   <h3>{robo.nome}</h3>
//                   <p className="descricao">{robo.descricao || "— sem descrição —"}</p>
//                 </>
//               )}
//             </div>

//             <div className="card-body">
//               <div className="status-row">
//                 <span>Status:</span>
//                 <button
//                   className={`status-btn ${robo.ativo ? "ativo" : "inativo"}`}
//                   onClick={() => toggleAtivo(robo)}
//                 >
//                   {robo.ativo ? "Ativo" : "Inativo"}
//                 </button>
//               </div>

//               <div className="meta">
//                 <div>
//                   <strong>Criado:</strong>{" "}
//                   {robo.created_at
//                     ? new Date(robo.created_at).toLocaleString("pt-BR")
//                     : "-"}
//                 </div>
//                 <div>
//                   <strong>Atualizado:</strong>{" "}
//                   {robo.updated_at
//                     ? new Date(robo.updated_at).toLocaleString("pt-BR")
//                     : "-"}
//                 </div>
//               </div>

//               <div className="parametros-ia">
//                 <strong>Parâmetros IA padrão:</strong>
//                 {pacoteDefault ? (
//                   <div className="pacote-info">
//                     <div>{pacoteDefault.nome}</div>
//                     <div className="small">{pacoteDefault.descricao}</div>
//                   </div>
//                 ) : (
//                   <div>Não encontrado</div>
//                 )}
//               </div>
//             </div>

//             <div className="card-footer">
//               {editandoId === robo.id ? (
//                 <>
//                   <button onClick={() => salvarEdicao(robo.id)}>Salvar</button>
//                   <button onClick={() => setEditandoId(null)}>Cancelar</button>
//                 </>
//               ) : (
//                 <>
//                   <button onClick={() => iniciarEdicao(robo)}>Editar</button>
//                   <button onClick={() => excluirRobo(robo.id)} className="danger">
//                     Excluir
//                   </button>
//                 </>
//               )}
//             </div>
//           </div>
//         ))}
//         {robos.length === 0 && !loading && (
//           <div className="nenhum-robo">Nenhum robô cadastrado.</div>
//         )}
//       </div>
//     </div>
//   );
// }

// export default Robos;


// import React, { useEffect, useState } from "react";
// import api from "./api";

// function Robos() {
//   const [robos, setRobos] = useState([]);
//   const [novoNome, setNovoNome] = useState("");
//   const [novaDescricao, setNovaDescricao] = useState("");
//   const [editandoId, setEditandoId] = useState(null);
//   const [edição, setEdição] = useState({}); // { [id]: { nome, descricao } }
//   const [loading, setLoading] = useState(false);

//   useEffect(() => {
//     carregarRobos();
//   }, []);

//   const carregarRobos = async () => {
//     setLoading(true);
//     try {
//       const res = await api.get("/robos");
//       setRobos(res.data);
//     } catch (err) {
//       alert("Erro ao carregar robôs");
//     } finally {
//       setLoading(false);
//     }
//   };

//   const criarRobo = async (e) => {
//     e.preventDefault();
//     if (!novoNome.trim()) {
//       alert("Nome é obrigatório");
//       return;
//     }
//     try {
//       await api.post("/robos", {
//         nome: novoNome.trim(),
//         descricao: novaDescricao.trim() || null,
//       });
//       setNovoNome("");
//       setNovaDescricao("");
//       await carregarRobos();
//     } catch (err) {
//       alert("Erro ao criar robô: " + (err?.response?.data?.detail || err.message));
//     }
//   };

//   const iniciarEdicao = (robo) => {
//     setEditandoId(robo.id);
//     setEdição((prev) => ({
//       ...prev,
//       [robo.id]: {
//         nome: robo.nome,
//         descricao: robo.descricao || "",
//       },
//     }));
//   };

//   const salvarEdicao = async (id) => {
//     const { nome, descricao } = edição[id] || {};
//     if (!nome || !nome.trim()) {
//       alert("Nome é obrigatório");
//       return;
//     }
//     try {
//       await api.put(`/robos/${id}`, {
//         nome: nome.trim(),
//         descricao: descricao.trim() || null,
//         ativo: robos.find((r) => r.id === id)?.ativo ?? true,
//       });
//       setEditandoId(null);
//       await carregarRobos();
//     } catch (err) {
//       alert("Erro ao editar robô: " + (err?.response?.data?.detail || err.message));
//     }
//   };

//   const toggleAtivo = async (robo) => {
//     try {
//       await api.put(`/robos/${robo.id}`, {
//         nome: robo.nome,
//         descricao: robo.descricao || null,
//         ativo: !robo.ativo,
//       });
//       await carregarRobos();
//     } catch (err) {
//       alert("Erro ao alterar status");
//     }
//   };

//   const excluirRobo = async (id) => {
//     if (!window.confirm("Tem certeza que deseja excluir este robô?")) return;
//     try {
//       await api.delete(`/robos/${id}`);
//       await carregarRobos();
//     } catch (err) {
//       alert("Erro ao excluir robô");
//     }
//   };

//   return (
//     <div className="robos-container">
//       <h2>🤖 Gerenciar Robôs</h2>

//       <form onSubmit={criarRobo} style={{ marginBottom: 20, display: "flex", gap: 8, flexWrap: "wrap" }}>
//         <input
//           type="text"
//           placeholder="Nome do novo robô"
//           value={novoNome}
//           onChange={(e) => setNovoNome(e.target.value)}
//           required
//           style={{ flex: "1 1 200px" }}
//         />
//         <input
//           type="text"
//           placeholder="Descrição (opcional)"
//           value={novaDescricao}
//           onChange={(e) => setNovaDescricao(e.target.value)}
//           style={{ flex: "1 1 300px" }}
//         />
//         <button type="submit">+ Criar Robô</button>
//       </form>

//       {loading ? (
//         <p>Carregando robôs...</p>
//       ) : (
//         <table className="robos-table" style={{ width: "100%", borderCollapse: "collapse" }}>
//           <thead>
//             <tr>
//               <th>ID</th>
//               <th>Nome</th>
//               <th>Descrição</th>
//               <th>Status</th>
//               <th>Criado em</th>
//               <th>Atualizado em</th>
//               <th>Ações</th>
//             </tr>
//           </thead>
//           <tbody>
//             {robos.map((robo) => (
//               <tr key={robo.id}>
//                 <td>{robo.id}</td>
//                 <td>
//                   {editandoId === robo.id ? (
//                     <input
//                       value={edição[robo.id]?.nome || ""}
//                       onChange={(e) =>
//                         setEdição((prev) => ({
//                           ...prev,
//                           [robo.id]: { ...prev[robo.id], nome: e.target.value },
//                         }))
//                       }
//                     />
//                   ) : (
//                     robo.nome
//                   )}
//                 </td>
//                 <td>
//                   {editandoId === robo.id ? (
//                     <input
//                       value={edição[robo.id]?.descricao || ""}
//                       onChange={(e) =>
//                         setEdição((prev) => ({
//                           ...prev,
//                           [robo.id]: { ...prev[robo.id], descricao: e.target.value },
//                         }))
//                       }
//                     />
//                   ) : (
//                     robo.descricao
//                   )}
//                 </td>
//                 <td>
//                   <button
//                     onClick={() => toggleAtivo(robo)}
//                     style={{
//                       background: robo.ativo ? "lightgreen" : "salmon",
//                       border: "none",
//                       padding: "5px 10px",
//                       borderRadius: 5,
//                       cursor: "pointer",
//                     }}
//                   >
//                     {robo.ativo ? "Ativo" : "Inativo"}
//                   </button>
//                 </td>
//                 <td>{robo.criado_em ? new Date(robo.criado_em).toLocaleString("pt-BR") : "-"}</td>
//                 <td>{robo.atualizado_em ? new Date(robo.atualizado_em).toLocaleString("pt-BR") : "-"}</td>
//                 <td>
//                   {editandoId === robo.id ? (
//                     <>
//                       <button onClick={() => salvarEdicao(robo.id)}>Salvar</button>
//                       <button onClick={() => setEditandoId(null)}>Cancelar</button>
//                     </>
//                   ) : (
//                     <>
//                       <button onClick={() => iniciarEdicao(robo)}>Editar</button>
//                       <button onClick={() => excluirRobo(robo.id)} style={{ color: "red" }}>
//                         Excluir
//                       </button>
//                     </>
//                   )}
//                 </td>
//               </tr>
//             ))}
//             {robos.length === 0 && (
//               <tr>
//                 <td colSpan={7} style={{ textAlign: "center" }}>
//                   Nenhum robô cadastrado.
//                 </td>
//               </tr>
//             )}
//           </tbody>
//         </table>
//       )}
//     </div>
//   );
// }

// export default Robos;