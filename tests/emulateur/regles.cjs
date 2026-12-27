// Recette isolée du réglage d'interface sur les règles de production existantes.
const assert=require('node:assert/strict'),fs=require('node:fs');
const {initializeTestEnvironment,assertSucceeds,assertFails}=require('@firebase/rules-unit-testing');
const {doc,getDoc,setDoc,deleteDoc,writeBatch}=require('firebase/firestore');
const host=process.env.FIRESTORE_EMULATOR_HOST;
if(!host||!/^(?:127\.0\.0\.1|localhost):\d+$/.test(host)) throw Error('Émulateur local requis');
(async()=>{
 const team='EQUIPE-FICTIVE-123',path='espaces/'+team+'/config/apparence';
 const env=await initializeTestEnvironment({projectId:'demo-planning-regles',firestore:{rules:fs.readFileSync('firestore.rules','utf8')}});
 try{
  await env.clearFirestore();
  await env.withSecurityRulesDisabled(async c=>{
   const db=c.firestore();
   await setDoc(doc(db,'membres/MedecinFictifDA'),{ini:'DA',espace:team,email:'da@example.test'});
   await setDoc(doc(db,'espaces/'+team+'/config/acces'),{codeSeul:false});
  });
  const a=env.authenticatedContext('AdminFictif1234').firestore(),m=env.authenticatedContext('MedecinFictifDA').firestore(),n=env.unauthenticatedContext().firestore();
  await assertSucceeds(setDoc(doc(a,path),{version:1,interface:'premium'}));
  assert.equal((await assertSucceeds(getDoc(doc(m,path)))).data().interface,'premium');
  await assertFails(getDoc(doc(n,path)));
  await assertFails(setDoc(doc(m,path),{version:1,interface:'classique'}));
  await assertFails(deleteDoc(doc(m,path)));
  await assertSucceeds(setDoc(doc(a,path),{version:1,interface:'classique'}));
  assert.equal((await assertSucceeds(getDoc(doc(m,path)))).data().interface,'classique');
  // Ce que lit un médecin validé, et ce qui reste réservé aux administrateurs.
  const S=(p)=>'espaces/'+team+'/'+p, lisibles=['config/parametres','config/saisie','config/astreintes','config/acces','config/conges','planning/publie','planning/rcp','indispos/x','astrIndispo/DB'],
   reserves=['config/offtrav','config/rcp','config/sauvegarde','config/notifications','planning/precedent','archives/2027-01'];
  for(const p of lisibles){await assertSucceeds(getDoc(doc(m,S(p))));await assertSucceeds(getDoc(doc(a,S(p))));await assertFails(getDoc(doc(n,S(p))));}
  for(const p of reserves){await assertFails(getDoc(doc(m,S(p))));await assertSucceeds(getDoc(doc(a,S(p))));}
  // Absence et motif écrits ensemble ; un collègue ne peut ni lire, ni remplacer, ni inventer un motif.
  await env.withSecurityRulesDisabled(async c=>{const db=c.firestore();
   await setDoc(doc(db,'membres/MedecinFictifDB'),{ini:'DB',espace:team,email:'db@example.test'});
   await setDoc(doc(db,S('planning/publie')),{end:24000,publieLe:1});await setDoc(doc(db,S('config/saisie')),{clotures:[],trous:[]});});
  const m2=env.authenticatedContext('MedecinFictifDB').firestore();
  const abs=(ini)=>({ini,d1:25000,d2:25000,periode:'Matin',motif:'',creeLe:1,statut:'attente'}), mot=(ini,uid)=>({ini,uid,motif:'fictif'});
  let lot=writeBatch(m);lot.set(doc(m,S('indispos/f1')),abs('DA'));lot.set(doc(m,'motifs/f1'),mot('DA','MedecinFictifDA'));await assertSucceeds(lot.commit());
  await assertSucceeds(getDoc(doc(m,'motifs/f1')));await assertFails(getDoc(doc(m2,'motifs/f1')));
  await assertFails(setDoc(doc(m2,'motifs/f1'),mot('DB','MedecinFictifDB')));
  await assertFails(setDoc(doc(m,'motifs/sans-absence'),mot('DA','MedecinFictifDA')));
  lot=writeBatch(m2);lot.set(doc(m2,S('indispos/f2')),abs('DB'));lot.set(doc(m2,'motifs/f2'),mot('DA','MedecinFictifDB'));await assertFails(lot.commit());
  assert.equal((await getDoc(doc(a,S('indispos/f2')))).exists(),false);
  // Page ouverte avant la mise à jour : absence puis motif, en deux envois.
  await assertSucceeds(setDoc(doc(m,S('indispos/f3')),abs('DA')));await assertSucceeds(setDoc(doc(m,'motifs/f3'),mot('DA','MedecinFictifDA')));
  lot=writeBatch(m);lot.delete(doc(m,S('indispos/f1')));lot.delete(doc(m,'motifs/f1'));await assertSucceeds(lot.commit());
  lot=writeBatch(a);lot.delete(doc(a,S('indispos/f3')));lot.delete(doc(a,'motifs/f3'));lot.delete(doc(a,'motifs/jamais-ecrit'));await assertSucceeds(lot.commit());
  console.log('Lectures de l’équipe, documents réservés, absences et motifs validés.');
  console.log('Réglage collectif : lecture médecin, refus écriture et retour classique validés.');
 }finally{await env.cleanup();}
})().catch(e=>{console.error(e);process.exitCode=1;});
