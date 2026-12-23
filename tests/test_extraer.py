from verifica_citas.extraer import extraer


def _resumen(texto, **kw):
    return [(c.ley.slug or c.ley.tipo, c.articulo, c.fraccion) for c in extraer(texto, **kw)]


def test_formas_basicas():
    assert _resumen("art. 17-A del CFF") == [("cff", "17-a", None)]
    assert _resumen("los artículos 14 y 16 constitucionales") == [
        ("cpeum", "14", None),
        ("cpeum", "16", None),
    ]
    assert _resumen("el 27 constitucional") == [("cpeum", "27", None)]
    assert _resumen("la fracción VIII del art. 14 de la LFDA") == [("lfda", "14", "VIII")]


def test_apartado_y_fraccion_despues():
    [c] = extraer("artículo 123, apartado A, fracción IV, de la Constitución")
    assert (c.ley.slug, c.articulo, c.apartado, c.fraccion) == ("cpeum", "123", "A", "IV")


def test_sufijos_y_ordinales():
    assert _resumen("artículo 3o. Bis de la LFT") == [("lft", "3-bis", None)]
    assert _resumen("artículo 1390 bis 49 del Código de Comercio") == [
        ("ccom", "1390-bis-49", None)
    ]
    assert _resumen("artículos 139 Quáter y 148 Bis del Código Penal Federal") == [
        ("cpf", "139-quater", None),
        ("cpf", "148-bis", None),
    ]


def test_rangos_de_articulos_y_fracciones():
    assert [a for _, a, _ in _resumen("artículos 1o. a 5o. de la LGSM")] == [
        "1",
        "2",
        "3",
        "4",
        "5",
    ]
    frs = [f for _, _, f in _resumen("las fracciones I a X del artículo 3 de la LFPA")]
    assert frs == ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
    assert [f for _, _, f in _resumen("fracción segunda del artículo 116 de la Constitución")] == [
        "II"
    ]


def test_continuacion_y_listas_con_punto_y_coma():
    assert _resumen("los artículos 5 de la LFT y 14 del CFF") == [
        ("lft", "5", None),
        ("cff", "14", None),
    ]
    texto = "reglamentaria de los artículos 25, párrafo tercero; 27, párrafos sexto y séptimo; 28, párrafo cuarto, de la Constitución"
    assert [a for _, a, _ in _resumen(texto)] == ["25", "27", "28"]


def test_ley_hereda_del_grupo_siguiente():
    texto = (
        "se reforman el párrafo quinto del artículo 25, los párrafos sexto y séptimo del artículo 27 "
        "y el párrafo cuarto del artículo 28 de la Constitución Política de los Estados Unidos Mexicanos"
    )
    assert {s for s, _, _ in _resumen(texto)} == {"cpeum"}


def test_referencias_hacia_atras():
    texto = "La Constitución, la LFT y el Código Penal Federal. Véanse los artículos 176 a 177 del citado Código y el 5 de la misma Ley."
    assert _resumen(texto) == [("cpf", "176", None), ("cpf", "177", None), ("lft", "5", None)]
    assert _resumen("artículo 48 de la LFT y el artículo 50 del mismo ordenamiento") == [
        ("lft", "48", None),
        ("lft", "50", None),
    ]


def test_leyes_fuera_y_desconocidas():
    [c] = extraer("artículo 10 de la Ley de Hidrocarburos")
    assert c.ley.tipo == "fuera" and "Abrogada" in c.ley.ley.nota
    [c] = extraer("artículo 7 del Reglamento de la Ley Federal del Trabajo")
    assert (
        c.ley.tipo == "desconocida" and c.ley.escrito == "Reglamento de la Ley Federal del Trabajo"
    )
    [c] = extraer("artículo 1916 del Código Civil para el Distrito Federal")
    assert (c.ley.tipo, c.ley.slug) == ("corpus", "cdmx_codigo_civil")


def test_esta_ley_y_ley_por_omision():
    [c] = extraer("el artículo 5 de esta Ley")
    assert c.ley.tipo == "sin_ley"
    [c] = extraer("el artículo 5 de esta Ley", ley_por_omision="LFT")
    assert c.ley.slug == "lft"


def test_no_son_citas():
    assert extraer("El artículo publicado el 5 de mayo de 2024 menciona 3 casos.") == []
    assert (
        extraer("conforme al numeral 3 del presente contrato y al artículo 5 de los estatutos")
        == []
    )
    assert extraer("el artículo segundo transitorio y el artículo 3 transitorio del decreto") == []


def test_posiciones_en_el_texto_original():
    texto = "Según el artículo 17-A del Código Fiscal de la Federación, se actualiza."
    [c] = extraer(texto)
    assert texto[c.inicio : c.fin] == "artículo 17-A del Código Fiscal de la Federación"


def test_ley_abrogada_y_fecha_propia():
    [c] = extraer("el artículo 220 de la Ley del Impuesto sobre la Renta que se abroga")
    assert c.ley.tipo == "desconocida" and "abrogada" in c.ley.escrito
    [c] = extraer("el artículo 47 de la LFT vigente hasta el 30 de noviembre de 2012")
    assert (c.ley.slug, c.fecha) == ("lft", "2012-11-30")
    [c] = extraer("el artículo 27 de la Ley Federal del Trabajo vigente en 2018")
    assert c.fecha == "2018-12-31"


# Fallas de la tercera medición a ciegas, con frases nuevas (no las de la muestra).


def test_listas_de_reforma_con_punto_y_coma_y_parrafos():
    texto = (
        "Se reforman los artículos 10; 12, primer y segundo párrafos; 15 y 20, fracción II; y "
        "se adicionan los artículos 30, con un párrafo segundo; 31, con los párrafos segundo a "
        "cuarto, y 33 de la Ley Federal del Trabajo."
    )
    assert _resumen(texto) == [
        ("lft", "10", None),
        ("lft", "12", None),
        ("lft", "15", None),
        ("lft", "20", "II"),
        ("lft", "30", None),
        ("lft", "31", None),
        ("lft", "33", None),
    ]


def test_parrafo_seguido_de_otro_articulo():
    # «y 7» es otro artículo, no un párrafo.
    assert _resumen("el artículo 5, párrafo segundo y 7 de la LFT") == [
        ("lft", "5", None),
        ("lft", "7", None),
    ]


def test_con_las_fracciones():
    texto = "Se adicionan los artículos 30 con un párrafo final y 31 con las fracciones IV a VI del CFF."
    assert _resumen(texto) == [
        ("cff", "30", None),
        ("cff", "31", "IV"),
        ("cff", "31", "V"),
        ("cff", "31", "VI"),
    ]


def test_rango_con_letra():
    assert _resumen("los artículos 17-H a 17-K del CFF") == [
        ("cff", "17-h", None),
        ("cff", "17-i", None),
        ("cff", "17-j", None),
        ("cff", "17-k", None),
    ]
    assert [c.articulo for c in extraer("artículos 353-M a 353-O de la LFT")] == [
        "353-m",
        "353-n",
        "353-ñ",
        "353-o",
    ]


def test_presente_decreto_no_es_la_ley_por_omision():
    [c] = extraer("conforme al artículo 5 del presente Decreto", ley_por_omision="lft")
    assert c.ley.slug is None and c.ley.tipo == "desconocida"


def test_transitorio_con_ley():
    [c] = extraer("el artículo 3 Transitorio de la Ley Federal del Trabajo")
    assert (c.ley.slug, c.articulo, c.ley.tipo) == (None, "3", "desconocida")
    assert "transitorio" in c.ley.motivo.lower()
    assert extraer("el artículo 3 transitorio del decreto") == []


def test_rotulo_de_articulo_de_decreto():
    assert _resumen("**ARTICULO 5o.-** Se reforma el artículo 7 de la LFT.") == [("lft", "7", None)]
    assert _resumen("Artículo 12.- El patrón deberá…", ley_por_omision="lft") == []
    # Al inicio, pero como cita: «Artículo 1253, fracción VI: $5,545».
    assert _resumen("Artículo 1253, fracción VI: $5,545.76", ley_por_omision="ccom") == [
        ("ccom", "1253", "VI")
    ]


def test_ley_al_final_de_una_frase_de_reforma():
    texto = "Las reformas a los artículos 2 y 4, así como al artículo 9 de la Ley de Amparo."
    assert _resumen(texto, ley_por_omision="cff") == [
        ("lamp", "2", None),
        ("lamp", "4", None),
        ("lamp", "9", None),
    ]
    # Fuera de una frase de reforma no se propaga.
    texto = "Conforme al artículo 2 y en términos del artículo 9 de la Ley de Amparo."
    assert _resumen(texto, ley_por_omision="cff")[0] == ("cff", "2", None)


def test_presente_ley_dentro_de_comillas():
    # Una sola ley antes de las comillas: «esta Ley» es esa.
    texto = "El artículo 5 de la Ley Federal del Trabajo dice: «en términos del artículo 3 de esta Ley»."
    assert _resumen(texto, ley_por_omision="cff") == [("lft", "5", None), ("lft", "3", None)]
    texto = 'La LFT, en su artículo 5, dispone: "conforme al artículo 9 de la presente Ley".'
    assert _resumen(texto, ley_por_omision="cff")[-1] == ("lft", "9", None)
    # Varias leyes antes de las comillas: no se sabe de cuál se copió.
    texto = (
        "El artículo 2 transitorio de la Ley Orgánica del Ejército, según el artículo 8 del CFF, "
        "“se aplica (…) en los términos del artículo 54 de la presente Ley”."
    )
    [*_, c] = extraer(texto, ley_por_omision="cff")
    assert (c.articulo, c.ley.slug, c.ley.tipo) == ("54", None, "desconocida")
    # Sin comillas, o con las comillas ya cerradas, sigue siendo la ley del documento.
    assert _resumen("el artículo 3 de esta Ley", ley_por_omision="cff") == [("cff", "3", None)]
    texto = "La LFT dice «trabajador» y el artículo 3 de esta Ley lo repite."
    assert _resumen(texto, ley_por_omision="cff")[-1] == ("cff", "3", None)


def test_en_su_articulo_remite_a_la_ley_nombrada():
    assert _resumen("La LFT, en su artículo 5, dispone", ley_por_omision="cff") == [
        ("lft", "5", None)
    ]
    texto = "La Ley Federal del Trabajo establece en sus artículos 1 y 2 que"
    assert _resumen(texto, ley_por_omision="cff") == [("lft", "1", None), ("lft", "2", None)]
    # La ley escrita después del artículo manda.
    texto = "La LFT, en su artículo 5 de la Ley de Amparo"
    assert _resumen(texto, ley_por_omision="cff") == [("lamp", "5", None)]
    # Si entre la ley y «en su» se abre otro sustantivo, «su» ya no es la ley.
    texto = "La LFT remite al Reglamento, que en su artículo 5"
    assert _resumen(texto, ley_por_omision="cff") == [("cff", "5", None)]


def test_articulos_con_numero_despues_de_guion():
    assert _resumen("artículo 58-1 de la LFPCA") == [("lfpca", "58-1", None)]
    assert _resumen("artículos 58, 58-2 y 58-A de la LFPCA") == [
        ("lfpca", "58", None),
        ("lfpca", "58-2", None),
        ("lfpca", "58-a", None),
    ]
    [c] = extraer("artículo 31-A-1 de la Ley Federal de Derechos")
    assert (c.articulo, c.etiqueta) == ("31-a-1", "31-A-1")
    [c] = extraer("artículo 270 Bis-1 de la Ley de Concursos Mercantiles")
    assert (c.ley.slug, c.articulo, c.etiqueta) == ("lcm", "270-bis-1", "270 Bis 1")
    assert _resumen("artículo 78 Novodecies de la Ley de Aviación Civil") == [
        ("lac", "78-novodecies", None)
    ]
    # Dos números con guion en orden ascendente no son una etiqueta: se ignoran, como antes.
    assert _resumen("artículos 14-16 de la LFT") == []


def test_leyes_nuevas_por_nombre_y_abreviatura():
    for texto, slug in (
        ("artículo 10 de la LIVA", "liva"),
        ("artículo 15 de la Ley del Seguro Social", "lss"),
        ("artículo 3 de la Ley Fintech", "lritf"),
        ("artículo 5 de la Ley de Planeación", "lplan"),
        ("artículo 5 de la Ley de Planeación y Transición Energética", "lpte"),
        ("artículo 17 de la Ley Federal de los Trabajadores al Servicio del Estado", "lftse"),
        ("artículo 2 del Código de Justicia Militar", "cjm"),
    ):
        assert [c.ley.slug for c in extraer(texto)] == [slug], texto
    # Una ley estatal con el mismo nombre no es la federal.
    [c] = extraer("artículo 5 de la Ley de Planeación del Estado de Jalisco")
    assert c.ley.slug is None


def test_sexties():
    texto = "artículo 135 Sexties de la Ley General de los Derechos de Niñas, Niños y Adolescentes"
    assert _resumen(texto) == [("lgdnna", "135-sexies", None)]


def test_rango_de_mas_de_treinta_articulos():
    # De la cuarta medición a ciegas (res4b-27): «40 a 84» sólo revisaba los extremos.
    articulos = [a for _, a, _ in _resumen("los artículos 29 a 38; 40 a 84; 86 de la LFT")]
    assert articulos == [str(n) for n in (*range(29, 39), *range(40, 85), 86)]
    # Un salto enorme no es un rango de artículos.
    assert len(_resumen("los artículos 5 a 900 de la LFT")) == 2


def test_varias_fracciones_antes_del_articulo():
    assert _resumen(
        "supuestos de las fracciones III, V y XII, previstas en el artículo 93 de la LFT"
    ) == [("lft", "93", "III"), ("lft", "93", "V"), ("lft", "93", "XII")]
    assert _resumen(
        "Se reforma la fracción IV y se deroga la fracción VII del artículo 5 de la LFT"
    ) == [("lft", "5", "IV"), ("lft", "5", "VII")]
    assert _resumen(
        "el inciso c) de la fracción I y en la fracción V del artículo 82 y la fracción VIII "
        "del artículo 84, del Código Fiscal de la Federación"
    ) == [("cff", "82", "I"), ("cff", "82", "V"), ("cff", "84", "VIII")]
    assert _resumen("se adicionan las fracciones X Bis y X Ter al artículo 58 de la LFT") == [
        ("lft", "58", "X Bis"),
        ("lft", "58", "X Ter"),
    ]


def test_fraccion_del_primer_articulo_de_la_lista():
    assert _resumen("la fracción V del artículo 100 y el artículo 461 de la LFT") == [
        ("lft", "100", "V"),
        ("lft", "461", None),
    ]
    # Con «los artículos» no se sabe de cuál es: no se asigna.
    assert _resumen("la fracción V de los artículos 100 y 461 de la LFT") == [
        ("lft", "100", None),
        ("lft", "461", None),
    ]


def test_fraccion_anterior_no_pasa_al_articulo_siguiente():
    texto = "123, Apartado A, fracción VII y Apartado B, fracción V; y un último párrafo al artículo 4o. de la LFT"
    assert ("lft", "4", "V") not in _resumen("los artículos " + texto)
    assert _resumen(
        "El artículo 47 de la LMV a las fracciones VII y VIII del artículo 41 del mismo ordenamiento"
    ) == [("lmv", "47", None), ("lmv", "41", "VII"), ("lmv", "41", "VIII")]


def test_listas_con_numerales_y_detalles():
    assert _resumen(
        "los artículos 15, numeral 9; 22, numerales 1 y 2; 66, numeral 1, inciso f); 90, "
        "numeral 1, fracción X, de la LFT"
    ) == [("lft", "15", None), ("lft", "22", None), ("lft", "66", None), ("lft", "90", "X")]
    assert _resumen(
        "los artículos 18-D, fracciones III y IV, y 18-J, fracciones II, inciso b) y III del CFF"
    ) == [
        ("cff", "18-d", "III"),
        ("cff", "18-d", "IV"),
        ("cff", "18-j", "II"),
        ("cff", "18-j", "III"),
    ]
    assert _resumen(
        "los artículos 2, con una fracción X; 56, con un tercer párrafo, y 78 Bis de la LFT"
    ) == [("lft", "2", "X"), ("lft", "56", None), ("lft", "78-bis", None)]
    assert _resumen("los artículos 83 Ter, fracción II y 83 Quat, fracción II de la LFT") == [
        ("lft", "83-ter", "II"),
        ("lft", "83-quater", "II"),
    ]


def test_ley_que_sigue_a_al_o_lleva_una_o_en_el_nombre():
    assert _resumen("se adiciona el artículo 28 Bis al Código Fiscal de la Federación") == [
        ("cff", "28-bis", None)
    ]
    assert [
        a
        for _, a, _ in _resumen(
            "los artículos 17 de la Ley del Impuesto sobre Tenencia o Uso de Vehículos o 19, "
            "fracciones VIII y IX, de la Ley del Impuesto Especial sobre Producción y Servicios"
        )
    ] == ["17", "19", "19"]


def test_letra_despues_de_un_bis_con_numero():
    for texto in ("artículo 77 bis 35 K de la LGS", "artículo 77 bis 35-K de la LGS"):
        assert [(c.articulo, c.ley.slug) for c in extraer(texto)] == [("77-bis-35-k", "lgs")]
    assert [c.articulo for c in extraer("artículo 77 bis 35 de la LGS")] == ["77-bis-35"]
