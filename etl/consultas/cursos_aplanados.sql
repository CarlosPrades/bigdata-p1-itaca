SELECT
    c."Anyo" || '_' || c.codigo AS clave,
    c.codigo AS curso_codigo,
    c.abreviatura AS curso_abreviatura,

    CASE
        WHEN c.nombre_cas LIKE 'Primero%'
            THEN 'Primero'
        ELSE 'Segundo'
    END AS primseg,

    ci.nombre_cas AS ciclo,
    ci.abreviatura AS ciclo_abreviatura,
    g.nombre_cas AS grado,
    f.nombre_cas AS familia

FROM FLOWFILE c

INNER JOIN FLOWFILE ci
    ON ci."Anyo" = c."Anyo"
    AND ci.codigo = c.padre

INNER JOIN FLOWFILE g
    ON g."Anyo" = ci."Anyo"
    AND g.codigo = ci.padre

INNER JOIN FLOWFILE f
    ON f."Anyo" = g."Anyo"
    AND f.codigo = g.padre

WHERE
    c.nombre_cas LIKE 'Primero%'
    OR c.nombre_cas LIKE 'Segundo%'