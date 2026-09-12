export const accounts = {
  admin: {
    role: "admin",
    title: "Administrateur",
    email: "admin@clinique.ma",
    password: "Admin@12345",
    menu: ["Dashboard", "Patients", "Medecins", "Rendez-vous", "Consultations", "Assistant"],
  },
  reception: {
    role: "reception",
    title: "Receptionniste",
    email: "reception@clinique.ma",
    password: "Reception@12345",
    menu: ["Dashboard", "Patients", "Rendez-vous", "Assistant"],
  },
  medecin: {
    role: "medecin",
    title: "Medecin",
    email: "medecin@clinique.ma",
    password: "Medecin@12345",
    menu: ["Dashboard", "Planning", "Patients", "Consultations", "Assistant"],
  },
};

export function findAccount(email, password) {
  return Object.values(accounts).find(
    (account) => account.email === email && account.password === password
  );
}
