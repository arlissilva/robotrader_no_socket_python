import React, { useEffect, useState } from "react";
import Calendar from "react-calendar";
import 'react-calendar/dist/Calendar.css';
import axios from "./api";

function CalendarioPnL({ onSelectDate }) {
  const [pnlDias, setPnlDias] = useState({});

  useEffect(() => {
    axios.get("/pnl/diario").then(res => {
      const formatado = {};
      res.data.forEach(item => {
        formatado[item.data] = item.pnl;
      });
      setPnlDias(formatado);
    });
  }, []);

  const tileClassName = ({ date, view }) => {
    if (view === "month") {
      const dataStr = date.toISOString().split("T")[0];
      const valor = pnlDias[dataStr];
      if (valor > 0) return "lucro";
      if (valor < 0) return "prejuizo";
    }
    return null;
  };

  const tileContent = ({ date }) => {
    const dataStr = date.toISOString().split("T")[0];
    const valor = pnlDias[dataStr];
    if (valor !== undefined) {
      const cor = valor >= 0 ? "green" : "red";
      return (
        <div style={{ fontSize: "0.75rem", color: cor }}>
          {valor.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
        </div>
      );
    }
    return null;
  };

  return (
    <div>
      <h2 style={{ marginBottom: "10px" }}>📅 Lucro/Prejuízo Diário</h2>
      <Calendar
        tileClassName={tileClassName}
        tileContent={tileContent}
        onClickDay={(date) => {
          const dataStr = date.toISOString().split("T")[0];
          onSelectDate(dataStr);
        }}
      />
    </div>
  );
}

export default CalendarioPnL;
