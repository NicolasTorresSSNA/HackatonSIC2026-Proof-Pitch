// Port a JavaScript de _fallback_simulate_scenarios y _fallback_recommend_youth_profile (app.py).
// Si cambia la fórmula en app.py, actualizar aquí también.
(function () {
  "use strict";

  // round() de Python: redondeo al par más cercano (banker's rounding) en el empate .5
  function pyRound(x, nd) {
    var f = Math.pow(10, nd || 0), y = x * f, r = Math.round(y);
    if (Math.abs(y % 1) === 0.5 && r % 2 !== 0) r -= 1;
    return r / f;
  }

  function clp(v) {
    var n = Math.round(v), s = n < 0 ? "-" : "";
    return s + "$" + Math.abs(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  }

  function fmt(v, kind) {
    switch (kind) {
      case "clp": return clp(v);
      case "pct": return v.toFixed(1).replace(".", ",") + "%";
      case "x": return v.toFixed(1).replace(".", ",") + "x";
      case "int": return Math.round(v).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".");
      default: return String(v);
    }
  }

  var TEMPORADAS = {
    verano: "Temporada Alta Verano (Dic - Feb)",
    anual: "Promedio Anual"
  };

  var DEFAULTS = { costo: 680000, margen: 60, subsidio: true, temporada: "verano" };

  function simulate(base, p) {
    var esVerano = p.temporada === "verano";
    var ventasRef = (esVerano && base.ventas_ref_verano_clp != null) ? base.ventas_ref_verano_clp : base.ventas_ref_anual_clp;
    var digital = (esVerano ? base.brecha_mensual_verano_clp : base.brecha_mensual_anual_clp) + base.recuperacion_pedidos_mes_clp;
    var meson = ventasRef * (esVerano ? 0.025 : 0.012);

    var margen = Math.max(Math.min(p.margen / 100, 0.85), 0.20);
    var subsidio = p.subsidio ? pyRound(Math.min(p.costo * 0.15, 115000), 0) : 0;
    var costoNeto = Math.max(p.costo - subsidio, 1);

    var factores = { pesimista: [0.45, 0.35], moderado: [0.75, 0.65], optimista: [0.95, 1.00] };
    var esc = {};
    Object.keys(factores).forEach(function (k) {
      var fd = factores[k][0], fm = factores[k][1];
      var brutas = digital * fd + meson * fm;
      var ingreso = pyRound(brutas * margen, 0);
      var ahorro = pyRound(base.recuperacion_pedidos_mes_clp * fd, 0);
      var retorno = ingreso + ahorro;
      var beneficio = pyRound(retorno - costoNeto, 0);
      esc[k] = {
        ventas_extra_brutas_clp: pyRound(brutas, 0),
        ingreso_adicional_clp: ingreso,
        ahorro_operativo_clp: ahorro,
        beneficio_neto_clp: beneficio,
        roi_pct: pyRound(beneficio / costoNeto * 100, 1),
        payback_meses: pyRound(costoNeto / Math.max(retorno, 1), 1)
      };
    });

    var mod = esc.moderado, nombre = TEMPORADAS[p.temporada];
    var veredicto = mod.beneficio_neto_clp > 0
      ? "Viable en " + nombre + ": deja un beneficio neto estimado de " + clp(mod.beneficio_neto_clp) +
        "/mes (ROI " + mod.roi_pct + "%) bajo supuesto de margen bruto " + p.margen.toFixed(0) + "%."
      : "Para este nivel de costo/margen en meses bajos conviene contratar en formato Media Jornada (bloque peak 09:30–14:00) " +
        "y pasar a Jornada Completa en temporada alta (Dic–Mar).";

    return {
      costo_neto_mensual_clp: pyRound(costoNeto, 0),
      subsidio_estimado_clp: subsidio,
      margen_supuesto_pct: p.margen,
      modo_temporada: nombre,
      escenarios: esc,
      viable: mod.beneficio_neto_clp > 0,
      recomendacion_financiera: veredicto
    };
  }

  function recommendProfile(kpis, presupuesto, meta) {
    presupuesto = presupuesto || 680000;
    meta = meta || {};
    var rubro = meta.rubro_texto || "panadería-pastelería";
    var peak = meta.franja_peak || "10:00–13:00 hrs";
    var habRubro = meta.habilidad_rubro || "stock diario de panadería, bollería y pastelería";

    var jc = presupuesto >= 580000;
    var modalidad = jc
      ? "Jornada Completa Temporada Alta (Dic–Mar, turnos focalizados en peak " + peak + ")"
      : "Media Jornada (20–30 hrs/sem en franja crítica " + peak + " y fines de semana)";
    var liq = pyRound(presupuesto * 0.84 / 1000, 0) * 1000;
    var rango = clp(Math.max(liq - 40000, 380000)) + " - " + clp(liq + 50000) + " líquido mensual (Supuesto configurable)";
    var cargo = "Asistente Junior de Ventas Digitales y Gestión de Encargos";
    var formacion = "Joven 18 a 29 años — Egresado/a o estudiante de Técnico en Administración, Comercio o Marketing Digital " +
      "(Litoral Central: El Quisco, Algarrobo, El Tabo, San Antonio)";
    var skills = [
      "Atención ágil por WhatsApp Business (60% del flujo) e Instagram (25%) con meta de respuesta ≤ 15 min",
      "Organización de comandas/encargos con hora de retiro y confirmación de pago/abono",
      "Manejo básico de planillas (Excel / Google Sheets) para " + habRubro,
      "Trato cordial en punto de entrega rápida para clientes locales y veraneantes"
    ];
    var tareas = [
      "Semana 1-2 (Diciembre): Configurar catálogo y respuestas rápidas en WhatsApp Business antes del peak de enero.",
      "Mes 1 (Enero): Cubrir 100% de consultas en horario crítico (" + peak + "), bajando mensajes sin responder (<5%).",
      "Mes 2-3 (Febrero-Marzo): Implementar confirmación previa en encargos de mayor ticket para reducir a la mitad pedidos no retirados."
    ];
    var just = "Los datos muestran que el " + kpis.tasa_sin_respuesta_pct + "% de las consultas digitales quedan sin responder porque coinciden con el " +
      "colapso del mesón (" + peak + "), pese a que cada encargo digital promedia " + clp(kpis.ticket_digital_clp) +
      " (vs " + clp(kpis.ticket_meson_clp) + " en mostrador). Un perfil joven nativo digital resuelve exactamente ese cuello de botella " +
      "en esta " + rubro + ".";
    var aviso = "📢 SE BUSCA TALENTO JUVENIL — " + cargo.toUpperCase() + "\n" +
      "Ubicación: Litoral Central (El Quisco / Algarrobo)\n" +
      "Modalidad: " + modalidad + "\n" +
      "Renta referencial: " + rango + " (postulable a Subsidio Empleo Joven SENCE)\n" +
      "Perfil: " + formacion + " — ¡No exigimos años de experiencia previa!\n\n" +
      "Tu misión en el equipo:\n" + tareas.map(function (t) { return "- " + t; }).join("\n") +
      "\n\nQué buscamos:\n" + skills.map(function (s) { return "- " + s; }).join("\n") +
      "\n\n¡Súmate esta temporada y lidera el canal digital de una " + rubro + " en pleno crecimiento!";
    return {
      cargo: cargo, modalidad: modalidad, rango_sueldo_clp: rango, formacion_sugerida: formacion,
      habilidades_clave: skills, tareas_impacto_90_dias: tareas, justificacion_match: just, aviso_laboral_texto: aviso
    };
  }

  window.ImpulsoSim = { simulate: simulate, recommendProfile: recommendProfile, clp: clp, fmt: fmt, pyRound: pyRound, DEFAULTS: DEFAULTS, TEMPORADAS: TEMPORADAS };
})();
