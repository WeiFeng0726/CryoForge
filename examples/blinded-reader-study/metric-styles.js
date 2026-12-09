'use strict';
const classes=['Favored','Allowed','Outlier'];
const geometry={colors:[0x46978e,0xe2ae4b,0xbf4645],labels:classes,bin:v=>v,format:v=>classes[v]};
window.metricStyles={
 q:{label:'Q-score',short:'Q',index:0,colors:[0xf3ead5,0xd7e9eb,0x9cc8d8,0x5894bc,0x265b92],labels:['<0','0 to <0.25','0.25 to <0.50','0.50 to <0.75','0.75 to 1'],bin:v=>v<0?0:v<.25?1:v<.50?2:v<.75?3:4,format:v=>v.toFixed(3)},
 clash:{label:'Steric clashes per residue',short:'Clashes',index:1,colors:[0x6eaaa3,0xedad54,0xdb754d,0xad343a],labels:['0','1','2','3+'],bin:v=>Math.min(v,3),format:v=>String(v)},
 rama:{label:'Ramachandran class',short:'Ramachandran',index:2,...geometry},
 rota:{label:'Side-chain rotamer class',short:'Rotamer',index:3,...geometry}
};
