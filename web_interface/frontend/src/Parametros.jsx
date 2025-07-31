import React, { useEffect, useState } from "react";
import api from "./api";
import { toast } from "react-toastify";

// Helper para um novo pacote "em branco"
const novoPacoteVazio = () => ({
  nome: "",
  descricao: "",
  params: {
    features: {
      triple_rsi: { enabled: true, periods: [6, 14, 21] },
      macd: { enabled: false, fast: 12, slow: 26, signal: 9 },
      sma: { enabled: false, windows: [9, 21, 50] },
      ema: { enabled: false, windows: [20] },
      returns: { enabled: true, window: 1 },
      vol: { enabled: false, window: 20, method: "std" }
    },
    filters: {
      tendencia: true,
      horario: { enabled: false, start: "10:15", end: "16:45" },
      volume: { enabled: false, min: 50 },
      pavio: { enabled: false, max_pct: 0.2 }
    },
    inference: {
      threshold: 0.7,
      close_signal: { enabled: true }
    }
  },
  is_default: false,
  ativo: true
});

export default function Parametros() {
  const [pacotes, setPacotes] = useState([]);
  const [editando, setEditando] = useState(null); // id do pacote que está sendo editado (ou "novo")
  const [form, setForm] = useState(novoPacoteVazio());

  // Carregar todos os pacotes ao abrir
  useEffect(() => {
    carregar();
  }, []);

  async function carregar() {
    try {
      const res = await api.get("/parametros_ia");
      setPacotes(res.data);
    } catch {
      toast.error("Erro ao carregar pacotes");
    }
  }

  // Preencher formulário para editar/exibir
  function editarPacote(pacote) {
    setEditando(pacote.id);
    setForm({
      ...pacote,
      // Garante compatibilidade se vier nulo
      params: pacote.params || novoPacoteVazio().params
    });
  }

  function editarNovo() {
    setEditando("novo");
    setForm(novoPacoteVazio());
  }

  function cancelar() {
    setEditando(null);
    setForm(novoPacoteVazio());
  }

  async function salvar() {
    try {
      if (editando === "novo") {
        await api.post("/parametros_ia", form);
        toast.success("Pacote criado!");
      } else {
        await api.put(`/parametros_ia/${form.id}`, form);
        toast.success("Pacote atualizado!");
      }
      cancelar();
      carregar();
    } catch (err) {
      toast.error("Erro ao salvar pacote");
    }
  }

  async function remover(id) {
    if (!window.confirm("Excluir este pacote?")) return;
    try {
      await api.delete(`/parametros_ia/${id}`);
      toast.success("Removido!");
      carregar();
    } catch {
      toast.error("Erro ao remover pacote");
    }
  }

  async function duplicar(id) {
    try {
      await api.post(`/parametros_ia/${id}/duplicar`);
      toast.success("Duplicado!");
      carregar();
    } catch {
      toast.error("Erro ao duplicar pacote");
    }
  }

  async function setDefault(id) {
    try {
      await api.post(`/parametros_ia/${id}/set_default`);
      toast.success("Pacote agora é o default!");
      carregar();
    } catch {
      toast.error("Erro ao definir como default");
    }
  }

  // Formulário amigável para features principais (apenas Triple RSI e threshold, MVP)
  function renderForm() {
    return (
      <div className="bg-zinc-800 p-5 rounded-xl shadow-lg mb-6 max-w-lg mx-auto">
        <h2 className="text-xl font-bold text-white mb-3">{editando === "novo" ? "Novo Pacote" : "Editar Pacote"}</h2>
        <div className="space-y-2">
          <input
            className="w-full p-2 rounded bg-zinc-700 text-white"
            placeholder="Nome do pacote"
            value={form.nome}
            onChange={e => setForm({ ...form, nome: e.target.value })}
          />
          <input
            className="w-full p-2 rounded bg-zinc-700 text-white"
            placeholder="Descrição"
            value={form.descricao}
            onChange={e => setForm({ ...form, descricao: e.target.value })}
          />
          <div className="bg-zinc-700 p-3 rounded text-white">
            <label>
              <input
                type="checkbox"
                checked={form.params.features.triple_rsi.enabled}
                onChange={e =>
                  setForm({
                    ...form,
                    params: {
                      ...form.params,
                      features: {
                        ...form.params.features,
                        triple_rsi: {
                          ...form.params.features.triple_rsi,
                          enabled: e.target.checked
                        }
                      }
                    }
                  })
                }
              />{" "}
              Triple RSI
            </label>
            <div className="flex gap-2 mt-1">
              {[0, 1, 2].map(i => (
                <input
                  key={i}
                  type="number"
                  className="w-16 p-1 rounded bg-zinc-800"
                  value={form.params.features.triple_rsi.periods[i]}
                  onChange={e => {
                    const newPeriods = [...form.params.features.triple_rsi.periods];
                    newPeriods[i] = parseInt(e.target.value) || 0;
                    setForm({
                      ...form,
                      params: {
                        ...form.params,
                        features: {
                          ...form.params.features,
                          triple_rsi: {
                            ...form.params.features.triple_rsi,
                            periods: newPeriods
                          }
                        }
                      }
                    });
                  }}
                />
              ))}
            </div>
          </div>
          <div className="bg-zinc-700 p-3 rounded text-white">
            <label>
              Threshold IA:
              <input
                type="number"
                step="0.01"
                className="w-20 ml-2 p-1 rounded bg-zinc-800"
                value={form.params.inference.threshold}
                onChange={e =>
                  setForm({
                    ...form,
                    params: {
                      ...form.params,
                      inference: {
                        ...form.params.inference,
                        threshold: parseFloat(e.target.value) || 0
                      }
                    }
                  })
                }
              />
            </label>
          </div>
          <div className="flex gap-2 mt-3">
            <button
              onClick={salvar}
              className="bg-green-600 hover:bg-green-700 text-white py-2 px-4 rounded"
            >
              Salvar
            </button>
            <button
              onClick={cancelar}
              className="bg-zinc-600 hover:bg-zinc-700 text-white py-2 px-4 rounded"
            >
              Cancelar
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-2xl mx-auto">
      <h2 className="text-2xl font-bold mb-4 text-white">⚙️ Pacotes de Parâmetros IA</h2>
      {!editando && (
        <>
          <button
            onClick={editarNovo}
            className="bg-blue-600 hover:bg-blue-700 text-white py-2 px-4 rounded mb-4"
          >
            Novo Pacote
          </button>
          <table className="w-full bg-zinc-800 rounded-xl overflow-hidden">
            <thead>
              <tr className="bg-zinc-900 text-white">
                <th className="p-2 text-left">Nome</th>
                <th className="p-2">Triple RSI</th>
                <th className="p-2">Threshold</th>
                <th className="p-2">Default</th>
                <th className="p-2">Ações</th>
              </tr>
            </thead>
            <tbody>
              {pacotes.map((p) => (
                <tr key={p.id} className="border-t border-zinc-700">
                  <td className="p-2">{p.nome}</td>
                  <td className="p-2">
                    {p.params?.features?.triple_rsi?.enabled
                      ? p.params.features.triple_rsi.periods.join(", ")
                      : "—"}
                  </td>
                  <td className="p-2">
                    {p.params?.inference?.threshold ?? "—"}
                  </td>
                  <td className="p-2 text-center">
                    {p.is_default ? "⭐" : ""}
                  </td>
                  <td className="p-2 flex gap-2">
                    <button
                      className="bg-yellow-600 hover:bg-yellow-700 text-white py-1 px-3 rounded text-xs"
                      onClick={() => editarPacote(p)}
                    >
                      Editar
                    </button>
                    <button
                      className="bg-cyan-700 hover:bg-cyan-800 text-white py-1 px-3 rounded text-xs"
                      onClick={() => duplicar(p.id)}
                    >
                      Duplicar
                    </button>
                    {!p.is_default && (
                      <button
                        className="bg-slate-600 hover:bg-slate-700 text-white py-1 px-3 rounded text-xs"
                        onClick={() => setDefault(p.id)}
                      >
                        Default
                      </button>
                    )}
                    <button
                      className="bg-red-700 hover:bg-red-800 text-white py-1 px-3 rounded text-xs"
                      onClick={() => remover(p.id)}
                    >
                      Excluir
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      {editando && renderForm()}
    </div>
  );
}


// import React, { useEffect, useState } from "react";
// import api from "./api";
// import { toast } from "react-toastify";

// export default function Parametros() {
//   const [parametros, setParametros] = useState({
//     rsi_6: 6,
//     rsi_14: 14,
//     rsi_21: 21,
//     limiar: 0.7,
//   });

//   useEffect(() => {
//     async function carregar() {
//       try {
//         const res = await api.get("/parametros");
//         setParametros(res.data);
//       } catch (err) {
//         toast.error("Erro ao carregar parâmetros");
//       }
//     }
//     carregar();
//   }, []);

//   const handleChange = (e) => {
//     const { name, value } = e.target;
//     setParametros({ ...parametros, [name]: value });
//   };

//   const salvar = async () => {
//     try {
//       await api.post("/parametros", {
//         rsi_6: parseInt(parametros.rsi_6),
//         rsi_14: parseInt(parametros.rsi_14),
//         rsi_21: parseInt(parametros.rsi_21),
//         limiar: parseFloat(parametros.limiar),
//       });
//       toast.success("Parâmetros salvos com sucesso!");
//     } catch (err) {
//       toast.error("Erro ao salvar parâmetros");
//     }
//   };

//   return (
//     <div className="max-w-md mx-auto bg-zinc-800 p-6 rounded-xl shadow-lg">
//       <h2 className="text-2xl font-bold mb-4 text-white">⚙️ Parâmetros da IA</h2>
//       <div className="grid gap-3">
//         <label className="text-white">
//           RSI 6:
//           <input
//             type="number"
//             name="rsi_6"
//             value={parametros.rsi_6}
//             onChange={handleChange}
//             className="w-full p-2 rounded bg-zinc-700 text-white"
//           />
//         </label>
//         <label className="text-white">
//           RSI 14:
//           <input
//             type="number"
//             name="rsi_14"
//             value={parametros.rsi_14}
//             onChange={handleChange}
//             className="w-full p-2 rounded bg-zinc-700 text-white"
//           />
//         </label>
//         <label className="text-white">
//           RSI 21:
//           <input
//             type="number"
//             name="rsi_21"
//             value={parametros.rsi_21}
//             onChange={handleChange}
//             className="w-full p-2 rounded bg-zinc-700 text-white"
//           />
//         </label>
//         <label className="text-white">
//           Limiar da IA:
//           <input
//             type="number"
//             step="0.01"
//             name="limiar"
//             value={parametros.limiar}
//             onChange={handleChange}
//             className="w-full p-2 rounded bg-zinc-700 text-white"
//           />
//         </label>
//         <button
//           onClick={salvar}
//           className="bg-green-600 hover:bg-green-700 text-white py-2 px-4 rounded mt-4"
//         >
//           Salvar Parâmetros
//         </button>
//       </div>
//     </div>
//   );
// }
