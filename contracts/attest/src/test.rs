extern crate std;
use super::*;
use soroban_sdk::{testutils::Address as _, Address, BytesN, Env};

fn setup() -> (Env, AttestClient<'static>, Address) {
    let env = Env::default();
    let admin = Address::generate(&env);
    let id = env.register(Attest, (admin.clone(),));
    let client = AttestClient::new(&env, &id);
    (env, client, admin)
}

#[test]
fn publish_and_read_back() {
    let (env, c, admin) = setup();
    env.mock_all_auths();
    let dg = BytesN::from_array(&env, &[7u8; 32]);
    c.publish(&20261216, &dg, &2907, &301_468_000, &46, &10);
    let s = c.get(&20261216).unwrap();
    assert_eq!((s.payments, s.usdc_stroops, s.payers, s.sellers_paid), (2907, 301_468_000, 46, 10));
    assert_eq!(s.digest, dg);
    assert_eq!(c.latest().unwrap().day, 20261216);
    assert_eq!(c.admin(), admin);
    assert!(c.get(&20261215).is_none());
}

#[test]
fn days_are_write_once_and_must_increase() {
    let (env, c, _) = setup();
    env.mock_all_auths();
    let dg = BytesN::from_array(&env, &[1u8; 32]);
    c.publish(&20261216, &dg, &1, &1, &1, &1);
    assert_eq!(c.try_publish(&20261216, &dg, &2, &2, &2, &2), Err(Ok(Error::AlreadyRecorded)));
    assert_eq!(c.try_publish(&20261215, &dg, &2, &2, &2, &2), Err(Ok(Error::NotNewer)));
    c.publish(&20261217, &dg, &2, &2, &2, &2);
    assert_eq!(c.latest().unwrap().payments, 2);
}

#[test]
fn rejects_bad_days() {
    let (env, c, _) = setup();
    env.mock_all_auths();
    let dg = BytesN::from_array(&env, &[1u8; 32]);
    assert_eq!(c.try_publish(&20261316, &dg, &1, &1, &1, &1), Err(Ok(Error::BadDay)));
    assert_eq!(c.try_publish(&20261200, &dg, &1, &1, &1, &1), Err(Ok(Error::BadDay)));
    assert_eq!(c.try_publish(&1216, &dg, &1, &1, &1, &1), Err(Ok(Error::BadDay)));
}

#[test]
#[should_panic]
fn only_admin_can_publish() {
    let (env, c, _) = setup();
    let dg = BytesN::from_array(&env, &[1u8; 32]);
    c.publish(&20261216, &dg, &1, &1, &1, &1); // no auth mocked
}
