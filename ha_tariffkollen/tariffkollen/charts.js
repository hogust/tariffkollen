/* Shared local Plotly rendering. No external resources. */
window.TariffCharts = {
  costs(target, rows, select, cumulativeRows=null, axis=null, cumulativeBars=false) {
    const css = getComputedStyle(document.documentElement);
    const color = key => css.getPropertyValue(key).trim();
    const parts = [['Fast avgift','fixed_sek','#8396a9'],['Överföring','known_transfer_sek','#4a9fc5'],['Effekt','effect_sek','#d6a04c']];
    const x = rows.map(r=>r.month);
    const categories=axis||x;
    const traces = [];
    const format = new Intl.NumberFormat('sv-SE',{maximumFractionDigits:0});
    const totals = (m,model) => {
      if(!m || m.message)return null;
      const values=[m.fixed_sek,m.known_transfer_sek,m[model==='pilot'?'known_effect_sek':'effect_sek']];
      if(!values.some(v=>v!=null))return null;
      return {amount:m.period_total_sek??m.total_sek??values.reduce((s,v)=>s+(v??0),0),partial:m.period_total_sek==null&&m.total_sek==null};
    };
    for (const [model, label] of [['fixed','Tidsdifferentierad'],['pilot','Timpris']]) {
      const models=rows.map(r=>model==='pilot'?r.pilot:r);
      const total=models.map((m,i)=>rows[i].expected_hours?totals(m,model):null);
      for (const [name,key,fill] of parts) {
        traces.push({type:'bar',name,legendgroup:key,showlegend:model==='fixed',offsetgroup:model,
          x,y:models.map((m,i)=>!rows[i].expected_hours||!m||m.message?null:(m[model==='pilot'&&key==='effect_sek'?'known_effect_sek':key]??null)),
          customdata:models.map((m,i)=>[label,!m||m.message?'Saknas':m.price_basis==='reserve'||m.price_basis==='mixed_reserve'?'Reservprisscenario':m.simulation?'Simulering':m.total_sek==null?'Preliminärt eller delbelopp':'Komplett',total[i]?(total[i].partial?'Delbelopp: ':'Totalt: ')+format.format(total[i].amount)+' kr':'Totalt: saknas']),
          marker:{color:fill,pattern:{shape:model==='pilot'?'/':''},opacity:models.map(m=>m?.total_sek==null?.6:1)},
          hovertemplate:'%{x}<br>%{customdata[0]} · %{customdata[1]}<br>'+name+': %{y:.2f} kr<br>%{customdata[2]}<extra></extra>'});
      }
      if(!cumulativeRows && rows.length<=36){
        traces.push({type:'bar',offsetgroup:model,x,y:total.map(t=>t?0:null),
          text:total.map(t=>t?(t.partial?'~':'')+format.format(t.amount):''),textposition:'outside',cliponaxis:false,
          marker:{color:'rgba(0,0,0,0)'},showlegend:false,hoverinfo:'skip',name:label+' totalsumma'});
      }
    }
    if(cumulativeRows){
      for(const [key,name,fill] of [['fixed','Ack. tidsdifferentierad','#688ed7'],['pilot','Ack. timpris','#2ba78b']]){
        const models=cumulativeRows.map(r=>key==='pilot'?r.pilot:r);
        const lineX=cumulativeRows.map(r=>r.month);
        for(const partial of [false,true]){
          const y=models.map((m,i)=>{
            if(!m)return null;
            if(!partial)return m.total_sek??null;
            return m.total_sek==null||(models[i+1]!=null&&models[i+1].total_sek==null)
              ?m.known_subtotal_sek??m.total_sek??null:null;
          });
          if(!y.some(v=>v!=null))continue;
          traces.push({type:'scatter',mode:'lines+markers',name:name+(partial?' · delbelopp':''),legendgroup:'total-'+key,x:lineX,y,yaxis:'y2',connectgaps:false,line:{color:fill,width:3,dash:partial?'dash':'solid'},marker:{size:5},hovertemplate:'%{x}<br>'+name+(partial?' · känt delbelopp':'')+': %{y:.2f} kr<extra></extra>'});
        }
      }
    }
    const layout={barmode:'relative',paper_bgcolor:color('--panel'),plot_bgcolor:color('--panel'),
      font:{color:color('--ink')},margin:{l:65,r:cumulativeRows?80:15,t:75,b:85},height:420,
      xaxis:{type:'category',categoryorder:'array',categoryarray:categories,...(axis?{range:[-.5,categories.length-.5]}:{}),tickmode:'array',tickvals:categories.filter((_,i)=>i%Math.max(1,Math.ceil(categories.length/18))===0),ticktext:categories.filter((_,i)=>i%Math.max(1,Math.ceil(categories.length/18))===0),automargin:true,title:'Vänster: tidsdifferentierad · Höger: timpris (randig)'},
      yaxis:{title:cumulativeBars?'Ack. priskomponenter (kr)':cumulativeRows?'kr per intervall':'kr inkl. moms',gridcolor:color('--line'),rangemode:'tozero'},
      ...(cumulativeRows?{yaxis2:{title:'Ack. totalkostnad (kr)',overlaying:'y',side:'right',showgrid:false,rangemode:'tozero'}}:{}),
      legend:{orientation:'h',y:1.15},hovermode:'closest'};
    return Plotly.react(target,traces,layout,{responsive:true,displaylogo:false,locale:'sv'}).then(()=>{
      if(target.removeAllListeners)target.removeAllListeners('plotly_click');
      target.on('plotly_click',e=>{const row=rows.find(r=>r.month===e.points[0]?.x);if(row&&select)select(row)});
    });
  },
  overview(target, rows, resolution, axis=null, cumulativeRows=rows) {
    if(resolution!=='hour'){
      const known=rows.map(row=>{
        const fill=(m,fields)=>m?{...m,...Object.fromEntries(fields.map(k=>[k,m[k]??m['partial_'+k]??null]))}:null;
        return {...fill(row,['fixed_sek','known_transfer_sek','effect_sek']),pilot:fill(row.pilot,['fixed_sek','known_transfer_sek','known_effect_sek'])};
      });
      return this.costs(target,known,null,cumulativeRows,axis,false);
    }
    rows=cumulativeRows;
    const css=getComputedStyle(document.documentElement);
    const color=k=>css.getPropertyValue(k).trim();
    const traces=[];
    for(const [key,name,fill] of [['fixed','Tidsdifferentierad','#688ed7'],['pilot','Timpris','#2ba78b']]){
      const models=rows.map(r=>key==='pilot'?r.pilot:r);
      // Separate complete and partial traces, sharing one legend entry.
      for(const partial of [false,true]){
        const y=models.map((m,i)=>{
          if(!m)return null;
          if(!partial)return m.total_sek??null;
          return m.total_sek==null||models[i+1]?.total_sek==null?m.known_subtotal_sek??m.total_sek??null:null;
        });
        traces.push({type:'scatter',mode:'lines',name:name+(partial?' · delbelopp':''),legendgroup:key,
          x:rows.map(r=>r.month),y,line:{color:fill,width:2.5,dash:partial?'dash':'solid'},connectgaps:false,
          hovertemplate:'%{x}<br>'+name+(partial?' · känt delbelopp':'')+': %{y:.2f} kr<extra></extra>'});
      }
    }
    const categories=axis||rows.map(r=>r.month);
    const ticks=categories.filter((r,i)=>i===0||r.slice(0,10)!==categories[i-1].slice(0,10));
    return Plotly.react(target,traces,{height:420,paper_bgcolor:color('--panel'),plot_bgcolor:color('--panel'),
      font:{color:color('--ink')},margin:{l:65,r:20,t:55,b:70},legend:{orientation:'h',y:1.15},
      xaxis:{type:'category',categoryorder:'array',categoryarray:categories,range:[-.5,categories.length-.5],
        tickmode:'array',tickvals:ticks.filter((_,i)=>i%3===0),ticktext:ticks.filter((_,i)=>i%3===0).map(r=>r.slice(8,10)+'/'+r.slice(5,7)),automargin:true},
      yaxis:{title:'Ackumulerat kr inkl. moms',rangemode:'tozero',gridcolor:color('--line')},hovermode:'x',dragmode:'zoom',uirevision:'overview-hour-'+categories[0]},
      {responsive:true,displaylogo:false});
  },
  forward(target, rows) {
    const css=getComputedStyle(document.documentElement);
    const color=k=>css.getPropertyValue(k).trim();
    const formatter=new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Stockholm',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'});
    const labels=rows.map(r=>formatter.format(new Date(r.hour)));
    const traces=['actual','preview'].map(basis=>({type:'bar',name:basis==='actual'?'Publicerat':'Preliminärt',x:rows.map(r=>r.hour),y:rows.map(r=>r.basis===basis&&r.price!=null?r.price*100:null),customdata:labels,marker:{color:basis==='actual'?'#4a9fc5':'#d6a04c',pattern:{shape:basis==='preview'?'/':''}},hovertemplate:'%{customdata}<br>%{y:.1f} öre/kW<extra>%{fullData.name}</extra>'}));
    const step=rows.length>96?24:rows.length>48?12:4;
    return Plotly.react(target,traces,{height:320,barmode:'overlay',paper_bgcolor:color('--panel'),plot_bgcolor:color('--panel'),font:{color:color('--ink')},margin:{l:65,r:15,t:45,b:80},legend:{orientation:'h'},xaxis:{type:'category',categoryorder:'array',categoryarray:rows.map(r=>r.hour),tickmode:'array',tickvals:rows.filter((_,i)=>i%step===0).map(r=>r.hour),ticktext:labels.filter((_,i)=>i%step===0),automargin:true},yaxis:{title:'öre/kW inkl. moms',gridcolor:color('--line'),rangemode:'tozero'}},{responsive:true,displaylogo:false});
  },
  peaks(target, report) {
    const css=getComputedStyle(document.documentElement);
    const color=key=>css.getPropertyValue(key).trim();
    const x=report.days.map(d=>d.day);
    const trace={type:'bar',x,y:report.days.map(d=>d.peak_kw),marker:{color:report.days.map(d=>d.verified_top?'#d6a04c':d.top_three?'#aa8554':'#8396a9')},customdata:report.days.map(d=>[d.peak_hour||'Ingen högpristid eller underlag',d.missing_high_hours]),hovertemplate:'%{x}<br>%{y:.2f} kW<br>%{customdata[0]}<br>Saknade högpristimmar: %{customdata[1]}<extra></extra>'};
    const shapes=report.average_kw==null?[]:[{type:'line',xref:'paper',x0:0,x1:1,y0:report.average_kw,y1:report.average_kw,line:{color:'#d6a04c',dash:'dash',width:2}}];
    return Plotly.react(target,[trace],{height:320,paper_bgcolor:color('--panel'),plot_bgcolor:color('--panel'),font:{color:color('--ink')},margin:{l:65,r:15,t:15,b:65},xaxis:{type:'category',categoryorder:'array',categoryarray:x},yaxis:{title:'kW',rangemode:'tozero',gridcolor:color('--line')},shapes},{responsive:true,displaylogo:false});
  }
};
