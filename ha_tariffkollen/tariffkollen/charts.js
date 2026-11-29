/* Shared local Plotly rendering. No external resources. */
window.TariffCharts = {
  costs(target, rows, select) {
    const css = getComputedStyle(document.documentElement);
    const color = key => css.getPropertyValue(key).trim();
    const parts = [['Fast avgift','fixed_sek','#8396a9'],['Överföring','known_transfer_sek','#4a9fc5'],['Effekt','effect_sek','#d6a04c']];
    const x = rows.map(r=>r.month);
    const traces = [];
    for (const [model, label] of [['fixed','Tidsdifferentierad'],['pilot','Timpris']]) {
      for (const [name,key,fill] of parts) {
        const models=rows.map(r=>model==='pilot'?r.pilot:r);
        traces.push({type:'bar',name,legendgroup:key,showlegend:model==='fixed',offsetgroup:model,
          x,y:models.map((m,i)=>!rows[i].expected_hours||!m||m.message?null:(m[model==='pilot'&&key==='effect_sek'?'known_effect_sek':key]??null)),
          customdata:models.map(m=>[label,!m||m.message?'Saknas':m.price_basis==='reserve'||m.price_basis==='mixed_reserve'?'Reservprisscenario':m.simulation?'Simulering':m.total_sek==null?'Preliminärt eller delbelopp':'Komplett']),
          marker:{color:fill,pattern:{shape:model==='pilot'?'/':''},opacity:models.map(m=>m?.total_sek==null?.6:1)},
          hovertemplate:'%{x}<br>%{customdata[0]} · %{customdata[1]}<br>'+name+': %{y:.2f} kr<extra></extra>'});
      }
    }
    const layout={barmode:'stack',paper_bgcolor:color('--panel'),plot_bgcolor:color('--panel'),
      font:{color:color('--ink')},margin:{l:65,r:15,t:55,b:85},height:420,
      xaxis:{type:'category',categoryorder:'array',categoryarray:x,tickmode:'array',tickvals:x,ticktext:x,automargin:true,title:'Vänster: tidsdifferentierad · Höger: timpris (randig)'},
      yaxis:{title:'kr inkl. moms',gridcolor:color('--line'),rangemode:'tozero'},
      legend:{orientation:'h',y:1.08},hovermode:'closest'};
    return Plotly.react(target,traces,layout,{responsive:true,displaylogo:false,locale:'sv'}).then(()=>{
      if(target.removeAllListeners)target.removeAllListeners('plotly_click');
      target.on('plotly_click',e=>{const row=rows.find(r=>r.month===e.points[0]?.x);if(row&&select)select(row)});
    });
  }
};
