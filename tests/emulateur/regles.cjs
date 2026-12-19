// Recette isolée du réglage d'interface sur les règles de production existantes.
const assert=require('node:assert/strict'),fs=require('node:fs');
const {initializeTestEnvironment,assertSucceeds,assertFails}=require('@firebase/rules-unit-testing');
const {doc,getDoc,setDoc,deleteDoc}=require('firebase/firestore');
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
  console.log('Réglage collectif : lecture médecin, refus écriture et retour classique validés.');
 }finally{await env.cleanup();}
})().catch(e=>{console.error(e);process.exitCode=1;});
