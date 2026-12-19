// Exécuter uniquement sous Firebase Emulator Suite et avec un projet demo-*.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {initializeTestEnvironment,assertSucceeds,assertFails} = require('@firebase/rules-unit-testing');
const {doc,getDoc,setDoc,deleteDoc,writeBatch} = require('firebase/firestore');
const projectId='demo-planning-regles', team='EQUIPE-FICTIVE-123', admin='AdminFictif1234';
const host=process.env.FIRESTORE_EMULATOR_HOST;
if(!host || !/^(?:127\.0\.0\.1|localhost):\d+$/.test(host)) throw Error('Émulateur local requis');
const esp='espaces/'+team, scope=(p)=>esp+'/'+p;
const member=(ini)=>({ini,espace:team,email:ini.toLowerCase()+'@example.test'});
const absence=(ini)=>({ini,d1:25000,d2:25000,periode:'Matin',motif:'',creeLe:1,statut:'attente'});
(async()=>{
 const env=await initializeTestEnvironment({projectId,firestore:{rules:fs.readFileSync('firestore.rules','utf8')}});
 try{
  await env.clearFirestore();
  await env.withSecurityRulesDisabled(async c=>{
   const db=c.firestore();
   for(const [p,d] of Object.entries({
    'membres/MedecinFictifDA':member('DA'),'membres/MedecinFictifDB':member('DB'),
    [scope('config/acces')]:{codeSeul:false,confidentialiteV2:true},
    [scope('config/parametres')]:{xlsx:'fictif'},[scope('config/conges')]:{fictif:true},
    [scope('config/apparence')]:{version:1,interface:'classique'},
    [scope('config/parametresEquipe')]:{medecins:['DA','DB']},
    [scope('parametresMedecins/DA')]:{offA:[1]},[scope('parametresMedecins/DB')]:{offA:[2]},
    [scope('congesMedecins/DA')]:{fictif:4},[scope('congesMedecins/DB')]:{fictif:8},
    [scope('planning/publie')]:{end:24000,publieLe:1},[scope('config/saisie')]:{clotures:[],trous:[]},
    [scope('archives/2027-01')]:{fictif:true},
    [scope('astrIndispo/DA')]:{ini:'DA',jours:[]},[scope('astrIndispo/DB')]:{ini:'DB',jours:[]},
   })) await setDoc(doc(db,p),d);
  });
  const a=env.authenticatedContext(admin).firestore(), da=env.authenticatedContext('MedecinFictifDA').firestore(),
   db=env.authenticatedContext('MedecinFictifDB').firestore(), anon=env.unauthenticatedContext().firestore();
  const get=(c,p)=>getDoc(doc(c,p));
  for(const p of ['config/parametres','config/conges','archives/2027-01','parametresMedecins/DB','congesMedecins/DB','astrIndispo/DB']){
   await assertFails(get(da,scope(p)));await assertSucceeds(get(a,scope(p)));
  }
  for(const p of ['planning/publie','config/apparence','config/parametresEquipe','parametresMedecins/DA','congesMedecins/DA','astrIndispo/DA']){
   await assertSucceeds(get(da,scope(p)));await assertFails(get(anon,scope(p)));
  }
  const apparence=scope('config/apparence');
  await assertFails(setDoc(doc(da,apparence),{version:1,interface:'premium'}));
  await assertFails(deleteDoc(doc(da,apparence)));
  await assertSucceeds(setDoc(doc(a,apparence),{version:1,interface:'premium'}));
  assert.equal((await get(db,apparence)).data().interface,'premium');
  await assertSucceeds(setDoc(doc(a,apparence),{version:1,interface:'classique'}));
  // Création conjointe d'une demande et d'un motif, puis tentative croisée.
  const path=scope('indispos/fictif'),motif='motifs/fictif';
  const batch=writeBatch(da);batch.set(doc(da,path),absence('DA'));batch.set(doc(da,motif),{ini:'DA',uid:'MedecinFictifDA',motif:'fictif'});
  await assertSucceeds(batch.commit());
  await assertSucceeds(get(da,motif));await assertFails(get(db,motif));
  await assertFails(setDoc(doc(db,motif),{ini:'DB',uid:'MedecinFictifDB',motif:'modification'}));
  await assertFails(setDoc(doc(da,'motifs/sans-demande'),{ini:'DA',uid:'MedecinFictifDA',motif:'fictif'}));
  const fail=writeBatch(db);fail.set(doc(db,scope('indispos/test-echec')),absence('DB'));
  fail.set(doc(db,'motifs/test-echec'),{ini:'DA',uid:'MedecinFictifDB',motif:'fictif'});
  await assertFails(fail.commit());assert.equal((await get(a,scope('indispos/test-echec'))).exists(),false);
  // Jeton par propriétaire, droit d'effacement administrateur sans accès à la lecture.
  const token={ini:'DA',espace:team,token:'a'.repeat(64)}, calendar='calendriersPrives/MedecinFictifDA';
  await assertSucceeds(setDoc(doc(da,calendar),token));await assertSucceeds(get(da,calendar));
  await assertFails(get(db,calendar));await assertFails(get(a,calendar));
  await assertFails(setDoc(doc(db,calendar),token));
  await assertSucceeds(deleteDoc(doc(a,calendar)));
  await assertSucceeds(deleteDoc(doc(a,'membres/MedecinFictifDA')));
  await assertFails(get(da,scope('planning/publie')));
  console.log('Règles Firestore réelles : accès, projections, motifs, atomicité et révocation validés.');
 }finally{await env.cleanup();}
})().catch(e=>{console.error(e);process.exitCode=1;});
