import React, { useEffect, useState } from "react";
import api from "./api";
import { toast } from "react-toastify";

export default function Parametros() {
  const [parametros, setParametros] = useState({
    rsi_6: 6,
    rsi_14: 14,
    rsi_21: 21,
    limiar: 0.7,
  });

  useEffect(() => {
    async function carregar() {
      try {
        const res = await api.get("/parametros");
        setParametros(res.data);
      } catch (err) {
        toast.error("Erro ao carregar parâmetros");
      }
    }
    carregar();
  }, []);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setParametros({ ...parametros, [name]: value });
  };

  const salvar = async () => {
    try {
      await api.post("/parametros", {
        rsi_6: parseInt(parametros.rsi_6),
        rsi_14: parseInt(parametros.rsi_14),
        rsi_21: parseInt(parametros.rsi_21),
        limiar: parseFloat(parametros.limiar),
      });
      toast.success("Parâmetros salvos com sucesso!");
    } catch (err) {
      toast.error("Erro ao salvar parâmetros");
    }
  };

  return (
    <div className="max-w-md mx-auto bg-zinc-800 p-6 rounded-xl shadow-lg">
      <h2 className="text-2xl font-bold mb-4 text-white">⚙️ Parâmetros da IA</h2>
      <div className="grid gap-3">
        <label className="text-white">
          RSI 6:
          <input
            type="number"
            name="rsi_6"
            value={parametros.rsi_6}
            onChange={handleChange}
            className="w-full p-2 rounded bg-zinc-700 text-white"
          />
        </label>
        <label className="text-white">
          RSI 14:
          <input
            type="number"
            name="rsi_14"
            value={parametros.rsi_14}
            onChange={handleChange}
            className="w-full p-2 rounded bg-zinc-700 text-white"
          />
        </label>
        <label className="text-white">
          RSI 21:
          <input
            type="number"
            name="rsi_21"
            value={parametros.rsi_21}
            onChange={handleChange}
            className="w-full p-2 rounded bg-zinc-700 text-white"
          />
        </label>
        <label className="text-white">
          Limiar da IA:
          <input
            type="number"
            step="0.01"
            name="limiar"
            value={parametros.limiar}
            onChange={handleChange}
            className="w-full p-2 rounded bg-zinc-700 text-white"
          />
        </label>
        <button
          onClick={salvar}
          className="bg-green-600 hover:bg-green-700 text-white py-2 px-4 rounded mt-4"
        >
          Salvar Parâmetros
        </button>
      </div>
    </div>
  );
}
